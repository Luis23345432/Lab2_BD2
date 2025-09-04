import os, csv, statistics as stats

from sequential_file import SequentialFile
from AVL import AVLFile

from benchmark_seq import benchmark_sequential, summarize as summarize_seq  # tu P3 del secuencial
from benchmark_avl import benchmark_avl, summarize as summarize_avl

try:
    import matplotlib.pyplot as plt
except Exception:
    plt = None

def _mean(x):
    return stats.fmean(x) if x else float("nan")

def _recoger_promedios(results: dict[str, list[float]]):
    return {
        "Insert": _mean(results.get("insert_ms", [])),
        "Search_present": _mean(results.get("search_present_ms", [])),
        "Search_absent": _mean(results.get("search_absent_ms", [])),
        "Range": _mean(results.get("range_ms", [])),
        "Remove": _mean(results.get("remove_ms", [])),
    }

def guardar_csv(rows, path="compare_perf.csv"):
    keys = ["system", "Insert", "Search_present", "Search_absent", "Range", "Remove"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow(r)
    print(f"CSV guardado en: {path}")

def plot_compare(seq_means: dict, avl_means: dict, outfile="compare_perf.png"):
    if plt is None:
        print("matplotlib no disponible; omitiendo gráfico comparativo.")
        return

    import matplotlib.pyplot as _plt

    ops = ["Insert", "Search_present", "Search_absent", "Range", "Remove"]
    xs = range(len(ops))
    seq_vals = [seq_means[o] for o in ops]
    avl_vals = [avl_means[o] for o in ops]

    width = 0.38
    _plt.figure(figsize=(9, 4.5))
    _plt.bar([x - width/2 for x in xs], seq_vals, width, label="Sequential")
    _plt.bar([x + width/2 for x in xs], avl_vals, width, label="AVL")
    _plt.xticks(list(xs), ["Insert", "Search (+)", "Search (–)", "Range", "Remove"], rotation=0)
    _plt.ylabel("Tiempo medio (ms)")
    _plt.title("Comparación de tiempos promedio – Sequential vs AVL")
    _plt.legend()
    _plt.tight_layout()
    _plt.savefig(outfile, dpi=160)
    print(f"Gráfico guardado en: {outfile}")

if __name__ == "__main__":
    CSV_FILE = "employee.csv"

    # Secuencial
    DATA_FILE = "employees_bench.dat"
    if os.path.exists(DATA_FILE):
        os.remove(DATA_FILE)
    sf = SequentialFile(DATA_FILE, k=256)   # cambia k a 32/64/256 para tu estudio
    if not os.path.exists(sf.filename) or os.path.getsize(sf.filename) == 0:
        print("[SEQ] Creando base desde CSV…")
        sf.load_csv(CSV_FILE)

    seq_results = benchmark_sequential(
        sf,
        n_search_present=300,
        n_search_absent=300,
        n_range=150,
        range_width=100,
        n_insert=500,
        n_remove=300,
        reps_each=1
    )
    print("\n[SEQ] " + summarize_seq(seq_results))

    # AVL
    AVL_BIN = "avl_perf.bin"
    avl = AVLFile(AVL_BIN)
    avl_results = benchmark_avl(
        avl,
        CSV_FILE,
        n_search_present=300,
        n_search_absent=300,
        n_range=150,
        range_width=100,
        n_insert=500,
        n_remove=300,
        reps_each=1,
        recreate_base=True
    )
    print("\n[AVL] " + summarize_avl(avl_results))

    # Export + gráfic
    seq_means = _recoger_promedios(seq_results)
    avl_means = _recoger_promedios(avl_results)

    rows = [{"system": "Sequential", **seq_means},
            {"system": "AVL", **avl_means}]
    guardar_csv(rows, path="compare_perf.csv")
    plot_compare(seq_means, avl_means, outfile="compare_perf.png")
