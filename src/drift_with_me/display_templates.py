"""Finite display-only formats for captions generated from canonical data."""

import re


def translate_generated(source, lookup):
    numeric = (
        (r"(\d+)件の処理結果を記録しました", "Recorded {} case results."),
        (r"見た場所 (\d+)/3", "Places seen {}/3"),
        (r"手元 (\d+)  引き渡し (\d+)/5", "Held {}  Delivered {}/5"),
        (r"確認 (\d+)/3", "Checked {}/3"),
        (r"確認 (\d+)/3 鍵あり", "Checked {}/3, key found"),
        (r"外勤報告  (\d+)/(\d+)", "Field report  {}/{}"),
        (r"選択 (\d+)/5・未確定", "Selected {}/5 · Unconfirmed"),
        (r"(\d+) 選択済", "{} selected"),
        (r"(\d+)月 第(\d+)週", "Month {}, week {}"),
        (r"(\d+)月", "Month {}"),
        (r"第(\d+)週", "Week {}"),
        (r"ウミウシを駆除 (\d+)/4", "Clear sea slugs {}/4"),
        (r"小株を集める (\d+)/5", "Collect plants {}/5"),
        (r"引き渡し (\d+)/5", "Deliver {}/5"),
        (r"あと(\d+)か所、外も見てこよう。", "Let's check {} more spots outside."),
        (r"水 ([\d.]+)\s+電力 ([\d.]+)\s+援護 (\d+)/1\s+(\S+)", "Water {}  Power {}  Aid {}/1  {}"),
        (
            r"水 ([\d.]+)\s+電力 ([\d.]+)\s+フジ援護 (\d+)/1\s+(\S+)",
            "Water {}  Power {}  Fuji {}/1  {}",
        ),
    )
    for pattern, english in numeric:
        match = re.fullmatch(pattern, source)
        if match:
            return english.format(*match.groups())
    match = re.fullmatch(r"案件 (\d+)/(\d+)  (.*)", source)
    if match:
        return f"Case {match[1]}/{match[2]}  {lookup(match[3])}"
    match = re.fullmatch(r"(任意・済|任意|済|未) (.+)", source)
    if match:
        status = {"任意・済": "Optional: done", "任意": "Optional", "済": "Done", "未": "To do"}
        return f"{status[match[1]]} {lookup(match[2])}"
    match = re.fullmatch(r"小端末を回収(.*)", source)
    if match:
        return f"Recover small terminal{match[1]}"
    match = re.fullmatch(r"三地点を確認済み。(.+)", source)
    if match:
        return f"All three sites checked. {lookup(match[1])}"
    match = re.fullmatch(r"(.+)は見られたね。(.+)は、次に来たときだな。", source)
    if match:
        seen, missing = (
            ", ".join(lookup(x) for x in group.split("、")) for group in match.groups()
        )
        return f"We saw {seen}. We'll check {missing} next time."
    return None
