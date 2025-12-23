from __future__ import annotations

from pathlib import Path
import json

from factory.core.paths import RunPaths
from factory.core.types import ProjectSpec
from factory.core.logging import setup_logger
from factory.core.manifest import RunManifest

from factory.io.loaders import load_yaml
from factory.io.rufus_parser import load_rufus
from factory.workflows.ingest import lock_inputs
from factory.workflows.toc_planning import derive_chapters
from factory.workflows.compile_template import compile_template
from factory.workflows.manuscript import write_chapter, assemble_book_md
from factory.workflows.qa import local_qa, find_repetitions
from factory.workflows.export import export_artifacts
from factory.agents.reviewer import review_chapter_llm, rewrite_excerpt

from factory.llm.ollama_client import OllamaClient
from factory.llm.router import ModelRouter

# Memory + indexing
from factory.memory.store import MemoryStore
from factory.memory.index import MemoryIndexer

# Prompt builder (load + required checks + retrieval per task)
from factory.prompts.builder import PromptBuilder


def run_end_to_end(
    project_root: Path,
    rufus_path: Path,
    run_id: str,
) -> Path:
    # ------------------------------------------------------------
    # Prepare run folders
    # ------------------------------------------------------------
    run_paths = RunPaths.for_run(project_root / "runs", run_id)
    run_paths.mkdirs()

    # ------------------------------------------------------------
    # Logger + Manifest
    # ------------------------------------------------------------
    logger = setup_logger(name="jarvis", log_file=run_paths.logs / "run.log")
    logger.info("Run started")

    manifest = RunManifest(
        run_id=run_id,
        inputs={"rufus": str(rufus_path)},
        configs={
            "models": "configs/models.yaml",
            "generation": "configs/generation.yaml",
            "policy": "configs/policy.yaml",
            "prompts": "configs/prompts.yaml",
            "qa": "configs/qa.yaml",
        },
    )
    manifest.save(run_paths.state / "run_manifest.json")

    try:
        # ------------------------------------------------------------
        # Load configs
        # ------------------------------------------------------------
        cfg_models = load_yaml(project_root / "configs" / "models.yaml")
        cfg_gen = load_yaml(project_root / "configs" / "generation.yaml")
        cfg_policy = load_yaml(project_root / "configs" / "policy.yaml")
        cfg_prompts = load_yaml(project_root / "configs" / "prompts.yaml")
        qa_cfg = load_yaml(project_root / "configs" / "qa.yaml")

        configs = {"models": cfg_models, "generation": cfg_gen, "policy": cfg_policy, "prompts": cfg_prompts}

        logger.info("Configs loaded")
        manifest.mark_step("load_configs")
        manifest.save(run_paths.state / "run_manifest.json")

        # ------------------------------------------------------------
        # Memory: build/update KB index once per run
        # ------------------------------------------------------------
        store = MemoryStore(project_root / "data" / "cache" / "memory.sqlite3")
        indexer = MemoryIndexer(store)
        indexed_ids = indexer.index_kb(project_root=project_root, include_rules=True, include_examples=True)

        logger.info(f"Memory KB indexed: {len(indexed_ids)} documents")
        manifest.mark_step("memory_index_kb")
        manifest.save(run_paths.state / "run_manifest.json")

        # ------------------------------------------------------------
        # Prompt builder + required prompt checks
        # ------------------------------------------------------------
        prompt_root = project_root / "src" / "factory"
        pb = PromptBuilder(
            project_root=project_root,
            prompt_root=prompt_root,
            cfg_prompts=cfg_prompts,
            store=store,
        )

        # Hard check: prompt files must exist at exact paths requested by you
        pb.assert_required_prompt_files()

        logger.info("Required prompt files found (compliance/listing/tests/orchestrator)")
        manifest.mark_step("check_required_prompts")
        manifest.save(run_paths.state / "run_manifest.json")

        # Load prompts used by pipeline (from prompts.yaml)
        system_prompt = pb.load("system")
        fill_template_prompt = pb.load("fill_template")
        build_toc_prompt = pb.load("build_toc")
        write_chapter_prompt = pb.load("write_chapter")

        reviewer_prompt = pb.load_direct("prompts/agents/reviewer.txt")
        rewrite_prompt = pb.load_direct("prompts/workflows/qa_review.txt")

        template_md = (project_root / "kb" / "templates" / "TEMPLATE.md").read_text(encoding="utf-8")
        rules = cfg_policy.get("guardrails", [])

        logger.info("Prompts and templates loaded")
        manifest.mark_step("load_prompts")
        manifest.save(run_paths.state / "run_manifest.json")

        # ------------------------------------------------------------
        # Parse + lock RUFUS
        # ------------------------------------------------------------
        rufus = load_rufus(rufus_path)
        lock_inputs(run_paths, rufus_path, rufus, configs)

        rufus_json_path = run_paths.artifacts_intermediate / "rufus.json"
        rufus_json_path.write_text(rufus.model_dump_json(indent=2), encoding="utf-8")

        logger.info("RUFUS parsed and inputs locked")
        manifest.mark_step("ingest_rufus")
        manifest.add_artifact("rufus_json", rufus_json_path)
        manifest.save(run_paths.state / "run_manifest.json")

        # ------------------------------------------------------------
        # LLM setup
        # ------------------------------------------------------------
        llm = OllamaClient(base_url=cfg_models["ollama"]["host"])
        router = ModelRouter(cfg_models)

        # ------------------------------------------------------------
        # Chapter planning
        # ------------------------------------------------------------
        default_words = cfg_gen.get("book", {}).get("target_words_per_chapter", 1800)
        chapters = derive_chapters(rufus, default_words)

        smoke = bool(cfg_gen.get("debug", {}).get("smoke_mode", False))
        if smoke:
            chapters = chapters[:1]  # 1 solo capitolo per verificare wiring

        project = ProjectSpec(
            run_id=run_id,
            rufus=rufus,
            rules=rules,
            chapters=chapters,
            metadata={"source_rufus": str(rufus_path)},
        )

        logger.info("Chapters planned")
        manifest.mark_step("toc_planning")
        manifest.save(run_paths.state / "run_manifest.json")

        # ------------------------------------------------------------
        # Retrieval per task: build prompts augmented with memory context
        # ------------------------------------------------------------
        fill_template_prompt_aug = pb.compose(
            base_prompt=fill_template_prompt,
            ctx=pb.context(
                query="PlottyBot TEMPLATE rules and how to fill STEP 1-5; writing style; reader profile; compliance",
                k=6,
            ),
        )

        build_toc_prompt_aug = pb.compose(
            base_prompt=build_toc_prompt,
            ctx=pb.context(
                query="How to build a strong test-prep TOC; chapter structure; pacing; practice sets; exam-prep best practices",
                k=6,
            ),
        )

        reviewer_prompt_aug = pb.compose(
            base_prompt=reviewer_prompt,
            ctx=pb.context(
                query="Compliance rules: no real exam items, no guarantees, no official claims; maintain tone; fix repetition",
                k=6,
            ),
        )

        write_chapter_prompt_aug = pb.compose(
            base_prompt=write_chapter_prompt,
            ctx=pb.context(
                query="Writing style rules; how PlottyBot structures chapters; use step-by-step explanations; practice questions are original",
                k=6,
            ),
        )

        # ------------------------------------------------------------
        # Compile TEMPLATE
        # ------------------------------------------------------------
        writer_cfg = router.pick("fill_template")

        filled_template = compile_template(
            llm=llm,
            model_cfg=writer_cfg,
            system_prompt=system_prompt,
            fill_template_prompt_tmpl=fill_template_prompt_aug,
            template_md=template_md,
            rules=rules,
            rufus_json=rufus.model_dump(),
        )

        filled_path = run_paths.artifacts_intermediate / "filled_template.md"
        filled_path.write_text(filled_template, encoding="utf-8")

        logger.info("Template compiled")
        manifest.mark_step("compile_template")
        manifest.add_artifact("filled_template", filled_path)
        manifest.save(run_paths.state / "run_manifest.json")

        # ------------------------------------------------------------
        # TOC lock
        # ------------------------------------------------------------
        toc_lock = (getattr(rufus, "toc_raw", None) or "").strip()
        if not toc_lock:
            toc_prompt = build_toc_prompt_aug.format(RUFUS_JSON=json.dumps(rufus.model_dump(), indent=2))
            toc_lock = llm.generate(
                model=writer_cfg["name"],
                prompt=toc_prompt,
                system=system_prompt,
                temperature=0.2,
                top_p=0.9,
            )

        toc_path = run_paths.artifacts_intermediate / "toc.lock.md"
        toc_path.write_text(toc_lock + "\n", encoding="utf-8")

        logger.info("TOC locked")
        manifest.mark_step("toc_lock")
        manifest.add_artifact("toc_lock", toc_path)
        manifest.save(run_paths.state / "run_manifest.json")

        # ------------------------------------------------------------
        # Write chapters + QA
        # ------------------------------------------------------------
        chapters_dir = run_paths.artifacts_manuscript / "chapters"
        chapters_dir.mkdir(parents=True, exist_ok=True)

        chapter_files: list[Path] = []
        ch_writer_cfg = router.pick("write_chapter")

        routing_tasks = cfg_models.get("routing", {}).get("tasks", {})
        reviewer_cfg = router.pick("qa_review") if "qa_review" in routing_tasks else router.pick("write_chapter")

        for ch in chapters:
            logger.info(f"Writing chapter {ch.chapter_id}")

            # Chapter-specific context (tightens retrieval)
            ctx_ch = pb.context(
                query=f"chapter topic: {ch.title} | include structure, examples, do and don't; test-prep pedagogy",
                k=4,
            )
            chapter_prompt_final = pb.compose(base_prompt=write_chapter_prompt_aug, ctx=ctx_ch)

            md = write_chapter(
                llm=llm,
                model_cfg=ch_writer_cfg,
                system_prompt=system_prompt,
                chapter_prompt_tmpl=chapter_prompt_final,
                project=project,
                ch=ch,
            )

            # Local QA
            lqa = local_qa(md, qa_cfg)

            # Local dedup hints
            ded = qa_cfg.get("dedup", {})
            if ded.get("enabled", True):
                reps = find_repetitions(
                    md,
                    threshold=float(ded.get("similarity_threshold", 0.92)),
                    min_len=int(ded.get("min_paragraph_len", 220)),
                )
                for a, b, s in reps[: int(ded.get("max_paragraphs_to_fix", 6))]:
                    lqa.issues.append(
                        {
                            "type": "REPETITION",
                            "severity": "medium",
                            "location": a[:120] + "...",
                            "reason": f"Paragraph similarity {s:.2f} suggests repetition.",
                        }
                    )

            # Reviewer loop
            max_iter = int(qa_cfg.get("review", {}).get("max_fix_iterations", 2))
            iter_n = 0

            while lqa.issues and iter_n < max_iter:
                rr = review_chapter_llm(
                    llm=llm,
                    reviewer_model_cfg=reviewer_cfg,
                    system_prompt=system_prompt,
                    reviewer_prompt_tmpl=reviewer_prompt_aug,
                    chapter_md=md,
                    qa_cfg=qa_cfg,
                )

                if rr.passed or not rr.rewrite_requests:
                    break

                for req in rr.rewrite_requests[:6]:
                    target = req.get("target", "")
                    instr = req.get("instruction", "")
                    if target and target in md:
                        rewritten = rewrite_excerpt(
                            llm=llm,
                            writer_model_cfg=ch_writer_cfg,
                            system_prompt=system_prompt,
                            rewrite_prompt_tmpl=rewrite_prompt,
                            rules=rules,
                            excerpt=target,
                            instruction=instr,
                        )
                        md = md.replace(target, rewritten, 1)

                lqa = local_qa(md, qa_cfg)
                iter_n += 1

            out = chapters_dir / f"{ch.chapter_id}.md"
            out.write_text(md + "\n", encoding="utf-8")
            chapter_files.append(out)

            manifest.mark_step(f"chapter:{ch.chapter_id}")
            manifest.save(run_paths.state / "run_manifest.json")

        # ------------------------------------------------------------
        # Assemble book
        # ------------------------------------------------------------
        book_md = assemble_book_md(chapter_files)
        book_md_path = run_paths.artifacts_manuscript / "book.md"
        book_md_path.write_text(book_md, encoding="utf-8")

        logger.info("Book assembled")
        manifest.mark_step("assemble_book")
        manifest.add_artifact("book_md", book_md_path)
        manifest.save(run_paths.state / "run_manifest.json")

        # ------------------------------------------------------------
        # Export
        # ------------------------------------------------------------
        out_cfg = cfg_gen.get("output", {})
        title = getattr(project.rufus, "title", None) or getattr(project.rufus, "project_name", None) or "JARVIS Book"

        export_artifacts(
            book_md_path=book_md_path,
            out_dir=run_paths.artifacts_final,
            title=title,
            build_docx=bool(out_cfg.get("build_docx", False)),
            build_pdf=bool(out_cfg.get("build_pdf", False)),
            run_id=run_id,  # ✅ useful for stable packaging/naming
        )

        logger.info("Export completed")
        manifest.mark_step("export")
        manifest.save(run_paths.state / "run_manifest.json")

        # ------------------------------------------------------------
        # COMPLETE
        # ------------------------------------------------------------
        manifest.complete()
        manifest.save(run_paths.state / "run_manifest.json")
        logger.info("Run completed successfully")

        return book_md_path

    except Exception as e:
        logger.exception("Run failed")
        manifest.fail(e)
        manifest.save(run_paths.state / "run_manifest.json")
        raise