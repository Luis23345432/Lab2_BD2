import os
import time, random, statistics as stats
from collections import defaultdict

from sequential_file import Employee, SequentialFile

try:
    import matplotlib.pyplot as plt
except Exception:
    plt = None

random.seed(42)

# Helpers

def _timeit(fn, *args, reps=1, **kwargs):
    out = None
    times = []
    for _ in range(reps):
        t0 = time.perf_counter()
        out = fn(*args, **kwargs)
        t1 = time.perf_counter()
        times.append((t1 - t0) * 1000.0)
    return times, out

def _mk_employee(new_id: int) -> Employee:
    return Employee(new_id, f"Bench{new_id}", 30, "Peru", "IT", "Dev", 3000.0, "01/01/2025")

def sample_ids_from_file(sf: SequentialFile, sample_n=200) -> list[int]:
    # Toma una muestra de IDs presentes
    ids = []
    if not os.path.exists(sf.filename) or os.path.getsize(sf.filename) == 0:
        return ids
    with open(sf.filename, "rb") as f:
        n = os.path.getsize(sf.filename) // Employee.SIZE
        step = max(1, n // sample_n)
        i = 0
        while i < n and len(ids) < sample_n:
            f.seek(i * Employee.SIZE)
            b = f.read(Employee.SIZE)
            if not b or len(b) < Employee.SIZE: break
            e = Employee.unpack(b)
            if e.emp_id > 0:
                ids.append(e.emp_id)
            i += step
    return ids

# bench

def benchmark_sequential(sf: SequentialFile,
                         n_search_present=200,
                         n_search_absent=200,
                         n_range=100,
                         range_width=50,
                         n_insert=300,
                         n_remove=200,
                         reps_each=1):
        # Corre baterías de medición y devuelve dict con tiempos en ms.

    results = defaultdict(list)

    #  muestras
    present_ids = sample_ids_from_file(sf, sample_n=max(n_search_present+n_remove, 50))
    if not present_ids:
        raise RuntimeError("No hay IDs presentes para muestrear. ¿Cargaste el CSV?")
    random.shuffle(present_ids)

    # IDs no existentes
    base_max = max(present_ids)
    absent_ids = [base_max + 10_000 + i for i in range(n_search_absent)]

    # Rangos
    rng_pairs = []
    for pid in random.sample(present_ids, min(n_range, len(present_ids))):
        rng_pairs.append((pid, pid + range_width))

    #  SEARCH (presentes)
    for pid in random.sample(present_ids, min(n_search_present, len(present_ids))):
        t, _ = _timeit(sf.search, pid, reps=reps_each)
        results["search_present_ms"].extend(t)

    #  SEARCH (ausentes)
    for aid in absent_ids:
        t, _ = _timeit(sf.search, aid, reps=reps_each)
        results["search_absent_ms"].extend(t)

    #  RANGE SEARCH
    for lo, hi in rng_pairs:
        t, out = _timeit(sf.rangeSearch, lo, hi, reps=reps_each)
        results["range_ms"].extend(t)
        results["range_results_len"].append(len(out) if isinstance(out, list) else 0)

    #  INSERT
    start_new = base_max + 100_000
    for i in range(n_insert):
        emp = _mk_employee(start_new + i)
        t, _ = _timeit(sf.insert, emp, reps=reps_each)
        results["insert_ms"].extend(t)

    #  REMOVE
    for pid in random.sample(present_ids, min(n_remove, len(present_ids))):
        t, _ = _timeit(sf.remove, pid, reps=reps_each)
        results["remove_ms"].extend(t)

    return results

def summarize(results: dict[str, list[float]]) -> str:
    def fmt(series):
        if not series: return "n/a"
        return (f"n={len(series)}, "
                f"mean={stats.fmean(series):.2f} ms, "
                f"median={stats.median(series):.2f} ms, "
                f"p95={stats.quantiles(series, n=100)[94]:.2f} ms")
    lines = []
    lines.append("== Resumen de tiempos (ms) ==")
    lines.append("Insert        : " + fmt(results.get("insert_ms", [])))
    lines.append("Search present: " + fmt(results.get("search_present_ms", [])))
    lines.append("Search absent : " + fmt(results.get("search_absent_ms", [])))
    lines.append("Range search  : " + fmt(results.get("range_ms", [])))
    lines.append("Remove        : " + fmt(results.get("remove_ms", [])))
    if "range_results_len" in results:
        rr = results["range_results_len"]
        if rr:
            lines.append(f"Range resultados: mean={stats.fmean(rr):.1f}, median={stats.median(rr):.1f}")
    return "\n".join(lines)

def plot_results(results: dict[str, list[float]], outfile="sequential_perf.png"):
    if plt is None:
        print("matplotlib no disponible; omitiendo gráfico.")
        return
    metrics = [
        ("Insert", results.get("insert_ms", [])),
        ("Search (presente)", results.get("search_present_ms", [])),
        ("Search (ausente)", results.get("search_absent_ms", [])),
        ("Range", results.get("range_ms", [])),
        ("Remove", results.get("remove_ms", [])),
    ]
    labels, means = [], []
    for name, series in metrics:
        if series:
            labels.append(name)
            means.append(stats.fmean(series))
    plt.figure(figsize=(8, 4.2))
    plt.bar(labels, means)
    plt.ylabel("Tiempo medio (ms)")
    plt.title("Sequential File – Tiempos promedio por operación")
    plt.tight_layout()
    plt.savefig(outfile, dpi=160)
    print(f"Gráfico guardado en: {outfile}")

# Main

if __name__ == "__main__":
    DATA_FILE = "employees_bench.dat"
    CSV_FILE  = "employee.csv"
    K_OVERFLOW = 256

    RECREATE_BASE = True
    if RECREATE_BASE and os.path.exists(DATA_FILE):
        os.remove(DATA_FILE)

    sf = SequentialFile(DATA_FILE, k=K_OVERFLOW)

    if not os.path.exists(sf.filename) or os.path.getsize(sf.filename) == 0:
        print("Creando base desde CSV…")
        sf.load_csv(CSV_FILE)

    for wid in sample_ids_from_file(sf, sample_n=50):
        _ = sf.search(wid)

    results = benchmark_sequential(
        sf,
        n_search_present=300,
        n_search_absent=300,
        n_range=150,
        range_width=100,
        n_insert=500,
        n_remove=300,
        reps_each=1
    )

    # Resumen y gráfico
    print(summarize(results))
    plot_results(results, outfile=f"sequential_perf_k{K_OVERFLOW}.png")
