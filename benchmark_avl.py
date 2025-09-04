import os, time, random, statistics as stats, csv
from collections import defaultdict

from AVL import AVLFile, Employee as AVLEmployee

try:
    import matplotlib.pyplot as plt
except Exception:
    plt = None

random.seed(42)

#Helper
def _timeit(fn, *args, reps=1, **kwargs):
    out = None
    times = []
    for _ in range(reps):
        t0 = time.perf_counter()
        out = fn(*args, **kwargs)
        t1 = time.perf_counter()
        times.append((t1 - t0) * 1000.0)
    return times, out

def _detect_delim(csv_path):
    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        sample = f.read(2048)
        return max([",", ";", "\t", "|"], key=lambda c: sample.count(c))

def ids_ejemplo_csv(csv_path, k_each_end=300):
    # Devuelve ids_ordenados, id_inexistente_grande. Toma k del inicio y k del final del CSV.
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"No existe el CSV: {csv_path}")
    delim = _detect_delim(csv_path)
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f, delimiter=delim)
        headers = next(reader)
        norm = ["".join(ch for ch in h.lower() if ch.isalnum()) for h in headers]
        cand = ["employeeid", "employee_id", "employee id", "id", "empid", "emp_id"]
        cand_norm = ["".join(ch for ch in c.lower() if ch.isalnum()) for c in cand]
        try:
            id_idx = next(i for i, h in enumerate(norm) if h in set(cand_norm))
        except StopIteration:
            raise KeyError(f"No se encontró columna de ID. Encabezados: {headers}")

        filas = list(reader)
        toma = filas[:k_each_end] + filas[-k_each_end:] if len(filas) >= k_each_end else filas
        ids = []
        for r in toma:
            try:
                ids.append(int(r[id_idx]))
            except Exception:
                pass

    ids = sorted(list(dict.fromkeys(ids)))
    non_exist = (max(ids) + 10_000) if ids else 99_999_999
    return ids, non_exist

def summarize(results: dict[str, list[float]]) -> str:
    def fmt(series):
        if not series: return "n/a"
        return (f"n={len(series)}, "
                f"mean={stats.fmean(series):.2f} ms, "
                f"median={stats.median(series):.2f} ms, "
                f"p95={stats.quantiles(series, n=100)[94]:.2f} ms")
    lines = []
    lines.append("Resumen de tiempos (ms) ")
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

def plot_results(results: dict[str, list[float]], outfile="avl_perf.png"):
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
    plt.title("AVL File – Tiempos promedio por operación")
    plt.tight_layout()
    plt.savefig(outfile, dpi=160)
    print(f"Gráfico guardado en: {outfile}")

#Bbenchmark principal
def benchmark_avl(avl: AVLFile,
                  csv_path: str,
                  n_search_present=200,
                  n_search_absent=200,
                  n_range=100,
                  range_width=50,
                  n_insert=300,
                  n_remove=200,
                  reps_each=1,
                  recreate_base=True):

    results = defaultdict(list)

    avl.build_from_csv(csv_path)

    # Muestras de IDs y rangos
    present_ids, non_exist = ids_ejemplo_csv(csv_path, k_each_end=max(n_search_present + n_remove, 300))
    if not present_ids:
        raise RuntimeError("No hay IDs para muestrear desde el CSV.")

    random.shuffle(present_ids)
    base_max = max(present_ids)
    absent_ids = [base_max + 10_000 + i for i in range(n_search_absent)]

    rng_pairs = []
    for pid in random.sample(present_ids, min(n_range, len(present_ids))):
        rng_pairs.append((pid, pid + range_width))

    # SEARCH (presentes)
    for pid in random.sample(present_ids, min(n_search_present, len(present_ids))):
        t, _ = _timeit(avl.search, pid, reps=reps_each)
        results["search_present_ms"].extend(t)

    #SEARCH (ausentes)
    for aid in absent_ids:
        t, _ = _timeit(avl.search, aid, reps=reps_each)
        results["search_absent_ms"].extend(t)

    # RANGE
    for lo, hi in rng_pairs:
        t, out = _timeit(avl.range_search, lo, hi, reps=reps_each)
        results["range_ms"].extend(t)
        results["range_results_len"].append(len(out) if isinstance(out, list) else 0)

    # INSERT
    start_new = base_max + 100_000
    for i in range(n_insert):
        emp = AVLEmployee(start_new + i, f"AVLBench{start_new+i}", 30, "Peru", "IT", "Dev", 3000.0, "01/01/2025")
        t, _ = _timeit(avl.insert, emp, reps=reps_each)
        results["insert_ms"].extend(t)

    # REMOVE (IDs existentes)
    for pid in random.sample(present_ids, min(n_remove, len(present_ids))):
        t, _ = _timeit(avl.delete, pid, reps=reps_each)
        results["remove_ms"].extend(t)

    return results

if __name__ == "__main__":
    import tempfile, time

    CSV_FILE = "employee.csv"

    OUT_DIR = os.path.join(os.path.dirname(__file__), "out")
    os.makedirs(OUT_DIR, exist_ok=True)

    AVL_BIN = os.path.join(OUT_DIR, f"avl_perf_{int(time.time())}.bin")

    try:
        with open(AVL_BIN, "wb") as _f:
            _f.write(b"\x00" * 128)
    except PermissionError:
        AVL_BIN = os.path.join(tempfile.gettempdir(), f"avl_perf_{int(time.time())}.bin")
        with open(AVL_BIN, "wb") as _f:
            _f.write(b"\x00" * 128)

    avl = AVLFile(AVL_BIN)

    results = benchmark_avl(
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

    print(summarize(results))
    plot_results(results, outfile="avl_perf.png")

