from __future__ import annotations
from dataclasses import dataclass
from typing import List, Dict, Any, Tuple
import re
from difflib import SequenceMatcher

def word_count(md: str) -> int:
    return len(re.findall(r"\b\w+\b", md or ""))

def heading_count(md: str) -> int:
    return len(re.findall(r"^\s*#{1,6}\s+\S+", md or "", flags=re.M))

def split_paragraphs(md: str) -> List[str]:
    # paragrafi: blocchi separati da riga vuota
    chunks = [p.strip() for p in re.split(r"\n\s*\n", md or "") if p.strip()]
    return chunks

def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()

def find_repetitions(md: str, threshold: float, min_len: int) -> List[Tuple[str, str, float]]:
    paras = split_paragraphs(md)
    reps = []
    for i in range(len(paras)):
        if len(paras[i]) < min_len:
            continue
        for j in range(i+1, len(paras)):
            if len(paras[j]) < min_len:
                continue
            s = similarity(paras[i], paras[j])
            if s >= threshold:
                reps.append((paras[i], paras[j], s))
    return reps

def policy_scan(md: str, forbidden_phrases: List[str]) -> List[str]:
    low = (md or "").lower()
    hits = []
    for ph in forbidden_phrases:
        if ph.lower() in low:
            hits.append(ph)
    return hits

@dataclass
class LocalQAResult:
    pass_min_checks: bool
    issues: List[Dict[str, Any]]

def local_qa(md: str, qa_cfg: dict) -> LocalQAResult:
    issues: List[Dict[str, Any]] = []

    gates = qa_cfg.get("quality_gates", {})
    min_words = gates.get("min_words_per_chapter", 0)
    max_words = gates.get("max_words_per_chapter", 10**9)
    min_headings = gates.get("min_headings_per_chapter", 0)

    wc = word_count(md)
    hc = heading_count(md)

    if wc < min_words:
        issues.append({"type": "STRUCTURE", "severity": "high",
                       "location": "chapter", "reason": f"Too short: {wc} words < {min_words}"})
    if wc > max_words:
        issues.append({"type": "STRUCTURE", "severity": "high",
                       "location": "chapter", "reason": f"Too long: {wc} words > {max_words}"})
    if hc < min_headings:
        issues.append({"type": "STRUCTURE", "severity": "high",
                       "location": "headings", "reason": f"Too few headings: {hc} < {min_headings}"})

    forbidden = gates.get("forbidden_phrases", [])
    hits = policy_scan(md, forbidden)
    for h in hits:
        issues.append({"type": "POLICY", "severity": "high",
                       "location": "text", "reason": f"Forbidden/risky phrase detected: {h}"})

    # required section heuristic: at least one keyword from each bucket
    req_buckets = gates.get("required_sections_any_of", [])
    low = (md or "").lower()
    for bucket in req_buckets:
        if not any(k.lower() in low for k in bucket):
            issues.append({"type": "MISSING_SECTION", "severity": "medium",
                           "location": "chapter", "reason": f"Missing any of: {bucket}"})

    return LocalQAResult(pass_min_checks=len([i for i in issues if i["severity"] == "high"]) == 0, issues=issues)