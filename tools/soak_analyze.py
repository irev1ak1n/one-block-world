"""Analyses the output of tools/soak.py (test-results/soak/<version>/) and writes docs/soak-report.md.

Statistics use only what the real servers logged. Probabilities are exact Poisson sums for single items and a
Wilson-Hilferty approximation for the chi-square tails.
"""
import json
import math
import re
import statistics
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOAK = ROOT / "test-results" / "soak"
VERSIONS = ["26.3", "1.21.1", "1.20.1"]
TRACKED = ["ender_pearl", "end_portal_frame", "ender_eye", "blaze_rod", "blaze_powder", "obsidian",
           "flint_and_steel", "mace"]
EXCLUDED = {"air", "bedrock", "barrier", "light", "command_block", "chain_command_block", "repeating_command_block",
            "command_block_minecart", "structure_block", "structure_void", "jigsaw", "test_block",
            "test_instance_block", "debug_stick", "knowledge_book", "filled_map", "written_book",
            "reinforced_deepslate"}


def poisson_cdf(k, lam):
    """P(X <= k)."""
    if k < 0:
        return 0.0
    term = math.exp(-lam)
    total = term
    for i in range(1, k + 1):
        term *= lam / i
        total += term
    return min(1.0, total)


def poisson_sf(k, lam):
    """P(X >= k)."""
    return 1.0 - poisson_cdf(k - 1, lam) if k > 0 else 1.0


def chi2_upper_tail(x, df):
    z = ((x / df) ** (1 / 3) - (1 - 2 / (9 * df))) / math.sqrt(2 / (9 * df))
    return 0.5 * math.erfc(z / math.sqrt(2))


def short(item):
    return item.replace("minecraft:", "")


def load(version):
    base = SOAK / version
    summary = json.loads((base / "summary.json").read_text())
    pool_text = (base / "pool.txt").read_text().split(" ", 2)
    pool = pool_text[2].split(",")
    registered = (base / "registered.txt").read_text().split(",")
    draws = []
    for line in (base / "draws.tsv").read_text().splitlines()[1:]:
        ms, tick, player, item, source, outcome = line.split("\t")
        draws.append((int(ms), int(tick), player, item, source, outcome))
    clears = [int(l.split("\t")[1]) for l in (base / "clears.tsv").read_text().splitlines()[1:]]
    metrics = [json.loads(l) for l in (base / "metrics.jsonl").read_text().splitlines() if l.strip()]
    log = (base / "latest.log").read_text(errors="replace") if (base / "latest.log").exists() else ""
    return summary, pool, registered, draws, clears, metrics, log


def slope_per_hour(points):
    """Least-squares slope of (seconds, value) in value per hour."""
    points = [(t, v) for t, v in points if v is not None]
    if len(points) < 3:
        return None
    mt = statistics.mean(t for t, _ in points)
    mv = statistics.mean(v for _, v in points)
    den = sum((t - mt) ** 2 for t, _ in points)
    return sum((t - mt) * (v - mv) for t, v in points) / den * 3600 if den else None


def analyse(version):
    summary, pool, registered, draws, clears, metrics, log = load(version)
    start_ms = summary["start_epoch_ms"][1]
    stop_ms = summary["stop_epoch_ms"][0]
    inside = [d for d in draws if start_ms <= d[0] <= stop_ms]
    n = len(inside)
    p = len(pool)
    lam = n / p
    counts = Counter(d[3] for d in inside)
    result = {"version": version, "measured_seconds": summary["measured_seconds"], "draws_logged": len(draws),
              "draws_in_window": n, "pool_size": p, "registered": len(registered)}

    result["sources"] = dict(Counter(d[4] for d in inside))
    result["outcomes"] = dict(Counter(d[5] for d in inside))
    result["players"] = dict(Counter(d[2] for d in inside))
    result["pool_duplicates"] = [i for i, c in Counter(pool).items() if c > 1]
    result["registered_duplicates"] = [i for i, c in Counter(registered).items() if c > 1]
    result["not_in_pool"] = sorted(short(i) for i in set(registered) - set(pool))
    result["excluded_found_in_pool"] = sorted(short(i) for i in set(pool) if short(i) in EXCLUDED)
    result["excluded_not_registered"] = sorted(EXCLUDED - {short(i) for i in registered})
    result["unexpected_exclusions"] = sorted(set(result["not_in_pool"]) - EXCLUDED)
    result["drawn_but_not_in_pool"] = sorted(set(counts) - set(pool))

    unique = len(counts)
    missing = sorted(short(i) for i in set(pool) - set(counts))
    expected_missing = p * (1 - 1 / p) ** n
    result["unique_received"] = unique
    result["missing_items"] = missing
    result["expected_missing"] = round(expected_missing, 3)

    observed = [counts.get(i, 0) for i in pool]
    chi2 = sum((o - lam) ** 2 / lam for o in observed)
    result["lambda"] = round(lam, 3)
    result["chi2"] = round(chi2, 1)
    result["chi2_df"] = p - 1
    result["chi2_p_upper"] = round(chi2_upper_tail(chi2, p - 1), 4)
    result["count_min"] = min(observed)
    result["count_max"] = max(observed)
    result["variance_to_mean"] = round(statistics.pvariance(observed) / lam, 3)
    ordered = sorted(((counts.get(i, 0), short(i)) for i in pool), reverse=True)
    result["most_drawn"] = ordered[:5]
    result["least_drawn"] = ordered[-5:]
    worst = max(observed, key=lambda o: abs(o - lam))
    result["max_abs_z"] = round(abs(worst - lam) / math.sqrt(lam), 2)
    result["expected_max_abs_z"] = round(math.sqrt(2 * math.log(p)), 2)

    bins = 20
    per_bin = Counter()
    index = {item: i for i, item in enumerate(pool)}
    for d in inside:
        if d[3] in index:
            per_bin[index[d[3]] * bins // p] += 1
    sizes = Counter(i * bins // p for i in range(p))
    bin_chi = sum((per_bin[b] - n * sizes[b] / p) ** 2 / (n * sizes[b] / p) for b in range(bins))
    result["position_bins_chi2"] = round(bin_chi, 1)
    result["position_bins_p_upper"] = round(chi2_upper_tail(bin_chi, bins - 1), 4)

    repeats = sum(1 for a, b in zip(inside, inside[1:]) if a[3] == b[3])
    result["consecutive_repeats"] = repeats
    result["expected_consecutive_repeats"] = round((n - 1) / p, 1)

    tracked = {}
    for name in TRACKED:
        item = f"minecraft:{name}"
        if item not in registered:
            tracked[name] = {"in_registry": False}
            continue
        o = counts.get(item, 0)
        times = [round((d[0] - start_ms) / 60000, 1) for d in inside if d[3] == item]
        tracked[name] = {"in_registry": True, "in_pool": item in pool, "observed": o,
                         "expected": round(lam, 2), "p_at_least": round(poisson_sf(o, lam), 4),
                         "p_at_most": round(poisson_cdf(o, lam), 4), "minutes": times}
    result["tracked"] = tracked

    ticks = [d[1] for d in inside]
    gaps = Counter(b - a for a, b in zip(ticks, ticks[1:]))
    result["tick_gap_histogram"] = dict(sorted(gaps.items())[:10])
    result["tick_span"] = ticks[-1] - ticks[0] if ticks else 0
    result["tick_expected_draws"] = (ticks[-1] - ticks[0]) // 10 + 1 if ticks else 0
    per_minute = {}
    for ms, tick, *_ in inside:
        per_minute.setdefault(int((ms - start_ms) // 60000), []).append((ms, tick))
    tps = []
    for minute, rows in per_minute.items():
        if len(rows) > 10:
            dt = (rows[-1][0] - rows[0][0]) / 1000
            if dt > 0:
                tps.append((rows[-1][1] - rows[0][1]) / dt)
    result["tps_per_minute"] = {"min": round(min(tps), 2), "mean": round(statistics.mean(tps), 2),
                                "max": round(max(tps), 2), "below_19": sum(1 for t in tps if t < 19)} if tps else None
    intervals = [b[0] - a[0] for a, b in zip(inside, inside[1:])]
    result["draw_interval_ms"] = {"mean": round(statistics.mean(intervals), 1), "max": max(intervals),
                                  "over_1000ms": sum(1 for i in intervals if i > 1000)}
    result["rate_per_second"] = round(n / summary["measured_seconds"], 4)

    inserted = result["outcomes"].get("INSERTED", 0)
    result["clear_total"] = summary["removed_by_clear"]
    result["inserted_minus_cleared"] = inserted - summary["removed_by_clear"]

    rss = [(m["t"], m["server_rss_mb"]) for m in metrics]
    heap = [(m["t"], (m.get("heap") or {}).get("used")) for m in metrics]
    result["server_rss_mb"] = {"first": rss[0][1], "last": rss[-1][1], "min": min(v for _, v in rss),
                               "max": max(v for _, v in rss), "slope_mb_per_hour": slope_per_hour(rss)}
    heap_values = [v for _, v in heap if v is not None]
    result["heap_used_mb"] = ({"min": min(heap_values), "max": max(heap_values),
                               "slope_mb_per_hour": slope_per_hour(heap)} if heap_values else None)
    result["min_free_system_mb"] = min(m["free_mb"] for m in metrics)
    result["cant_keep_up_total"] = metrics[-1]["cant_keep_up"]
    result["bot_inventory_max"] = max(m.get("bot_inventory_items", 0) for m in metrics)
    result["problems"] = summary["problems"]
    result["server_alive_at_end"] = summary["server_alive_at_end"]
    result["bot_connected_at_end"] = summary["bot_connected_at_end"]

    warnings = Counter()
    for line in log.splitlines():
        match = re.search(r"/(WARN|ERROR)\]: (.{0,110})", line)
        if match:
            warnings[match[1] + ": " + re.sub(r"\d+", "N", match[2])] += 1
    result["log_warnings"] = warnings.most_common(8)

    with (SOAK / version / "item-counts.tsv").open("w", encoding="utf-8") as out:
        out.write("item\tobserved\texpected\n")
        for item in pool:
            out.write(f"{short(item)}\t{counts.get(item, 0)}\t{lam:.3f}\n")
    return result


def pct(x):
    return f"{x * 100:.2f}%"


def report(results):
    lines = ["# Item distribution soak: results", ""]
    lines.append("Generated by `tools/soak_analyze.py` from `test-results/soak/<version>/`. All numbers come from the "
                 "real servers' own draw log (OneBlock with `-Doneblock.drawLog=true`).")
    lines.append("")
    lines.append("## Summary")
    lines.append("")
    lines.append("| | " + " | ".join(r["version"] for r in results) + " |")
    lines.append("|---|" + "---|" * len(results))

    def row(label, fn):
        lines.append(f"| {label} | " + " | ".join(str(fn(r)) for r in results) + " |")

    row("Measured distribution time (s)", lambda r: r["measured_seconds"])
    row("Draws in the window", lambda r: r["draws_in_window"])
    row("Draws per second", lambda r: r["rate_per_second"])
    row("Pool size (registered items)", lambda r: f"{r['pool_size']} ({r['registered']})")
    row("Unique items received", lambda r: r["unique_received"])
    row("Pool items never received", lambda r: f"{len(r['missing_items'])} (expected about {r['expected_missing']})")
    row("Mean draws per item (expected)", lambda r: r["lambda"])
    row("Least / most drawn item", lambda r: f"{r['count_min']} / {r['count_max']}")
    row("Chi-square (df), upper-tail p", lambda r: f"{r['chi2']} ({r['chi2_df']}), {r['chi2_p_upper']}")
    row("Variance / mean (1.0 for uniform)", lambda r: r["variance_to_mean"])
    row("Largest |z|, expected for uniform", lambda r: f"{r['max_abs_z']}, about {r['expected_max_abs_z']}")
    row("Pool-position bins (20) p", lambda r: r["position_bins_p_upper"])
    row("Back-to-back repeats (expected)", lambda r: f"{r['consecutive_repeats']} ({r['expected_consecutive_repeats']})")
    row("Source of every draw", lambda r: r["sources"])
    row("Outcomes", lambda r: r["outcomes"])
    row("Draws minus items removed by /clear", lambda r: r["inserted_minus_cleared"])
    row("Server ticks per second per minute (min / mean / max)",
        lambda r: r["tps_per_minute"] and f"{r['tps_per_minute']['min']} / {r['tps_per_minute']['mean']} / {r['tps_per_minute']['max']}")
    row("'Can't keep up' warnings", lambda r: r["cant_keep_up_total"])
    row("Server RSS MB (first, last, max)", lambda r: f"{r['server_rss_mb']['first']}, {r['server_rss_mb']['last']}, {r['server_rss_mb']['max']}")
    row("RSS trend (MB/hour)", lambda r: r["server_rss_mb"]["slope_mb_per_hour"] and round(r["server_rss_mb"]["slope_mb_per_hour"], 1))
    row("Heap used MB (min, max)", lambda r: r["heap_used_mb"] and f"{r['heap_used_mb']['min']}, {r['heap_used_mb']['max']}")
    row("Problems recorded by the runner", lambda r: len(r["problems"]))
    row("Server alive / bot connected at the end", lambda r: f"{r['server_alive_at_end']} / {r['bot_connected_at_end']}")
    lines.append("")

    lines.append("## Progression items")
    lines.append("")
    for r in results:
        lines.append(f"### {r['version']}  (expected {r['lambda']} per item in {r['draws_in_window']} draws)")
        lines.append("")
        lines.append("| Item | Observed | P(X >= observed) | P(X <= observed) | Minutes it arrived |")
        lines.append("|---|---|---|---|---|")
        for name, t in r["tracked"].items():
            if not t["in_registry"]:
                lines.append(f"| {name} | not in this version | | | |")
            else:
                lines.append(f"| {name} | {t['observed']} | {t['p_at_least']} | {t['p_at_most']} | {', '.join(map(str, t['minutes'][:12]))}{' ...' if len(t['minutes']) > 12 else ''} |")
        lines.append("")

    lines.append("## Checks")
    lines.append("")
    for r in results:
        lines.append(f"- **{r['version']}**: pool duplicates {r['pool_duplicates'] or 'none'}; registry duplicates "
                     f"{r['registered_duplicates'] or 'none'}; registered items not in the pool: {r['not_in_pool']}; "
                     f"excluded ids found in the pool: {r['excluded_found_in_pool'] or 'none'}; unexpected exclusions: "
                     f"{r['unexpected_exclusions'] or 'none'}; draws outside the pool: {r['drawn_but_not_in_pool'] or 'none'}; "
                     f"missing items: {r['missing_items'] or 'none'}; tick gaps between draws: {r['tick_gap_histogram']}; "
                     f"draw interval ms (mean, max, > 1 s): {r['draw_interval_ms']}; log warnings: {r['log_warnings'] or 'none'}.")
    lines.append("")
    lines.append("## Extremes")
    lines.append("")
    for r in results:
        lines.append(f"- **{r['version']}** most drawn: {r['most_drawn']}; least drawn: {r['least_drawn']}")
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    versions = [v for v in VERSIONS if (SOAK / v / "summary.json").exists()]
    results = [analyse(v) for v in versions]
    (SOAK / "analysis.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    text = report(results)
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "soak-report-data.md"
    out.write_text(text, encoding="utf-8")
    print(text)
