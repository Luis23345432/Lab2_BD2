import os
from benchmark_compare import guardar_csv
from sequential_file import SequentialFile
from AVL import AVLFile
from benchmark_seq import benchmark_sequential
from benchmark_avl import benchmark_avl

try:
    import matplotlib.pyplot as plt
except Exception:
    plt = None

OUT_DIR = os.path.join(os.path.dirname(__file__), "out")
os.makedirs(OUT_DIR, exist_ok=True)

def run_once(k, run_id, csv_file):
    import time, tempfile, errno

    # Secuencial
    data_file = os.path.join(OUT_DIR, f"employees_k{k}_run{run_id}.dat")
    if os.path.exists(data_file):
        try:
            os.remove(data_file)
        except PermissionError:
            # espera breve y reintenta una vez
            time.sleep(0.1)
            os.remove(data_file)

    sf = SequentialFile(data_file, k=k)
    if not os.path.exists(sf.filename) or os.path.getsize(sf.filename) == 0:
        print(f"[SEQ][k={k}][run={run_id}] Creando base desde CSV…")
        sf.load_csv(csv_file)

    seq_results = benchmark_sequential(
        sf,
        n_search_present=300, n_search_absent=300,
        n_range=150, range_width=100,
        n_insert=500, n_remove=300, reps_each=1
    )

    #  AVL
    def _prepare_avl_bin(base_dir):
        path = os.path.join(base_dir, f"avl_k{k}_run{run_id}_{int(time.time()*1000)}.bin")
        with open(path, "wb") as _f:
            _f.write(b"\x00" * 128)  # header dummy
        try:
            os.chmod(path, 0o666)   # asegúrate de RW
        except Exception:
            pass
        time.sleep(0.05)            # da tiempo a Windows/AV
        return path

    # intenta en ./out, si falla usa temp
    try:
        avl_bin = _prepare_avl_bin(OUT_DIR)
    except PermissionError:
        avl_bin = _prepare_avl_bin(tempfile.gettempdir())

    # Reintento con backoff al crear AVLFile y construir desde CSV
    last_err = None
    for attempt in range(5):  # 5 intentos
        try:
            avl = AVLFile(avl_bin)
            avl_results = benchmark_avl(
                avl, csv_file,
                n_search_present=300, n_search_absent=300,
                n_range=150, range_width=100,
                n_insert=500, n_remove=300, reps_each=1,
                recreate_base=True
            )
            break
        except PermissionError as e:
            last_err = e
            time.sleep(0.1 * (attempt + 1))
            # re-prepara archivo en temp por si OUT_DIR está bloqueado
            avl_bin = _prepare_avl_bin(tempfile.gettempdir())
        except FileNotFoundError as e:
            # por si build_from_csv espera existencia: re-prepara de nuevo
            last_err = e
            avl_bin = _prepare_avl_bin(tempfile.gettempdir())
            time.sleep(0.05)
    else:
        # si sale por el "for-else" no se logró abrir
        raise last_err

    return seq_results, avl_results

def agg(series_list):
    keys = set().union(*[s.keys() for s in series_list])
    out = {}
    for k in keys:
        vals = []
        for s in series_list:
            if k in s and s[k] and isinstance(s[k], list):
                vals.extend(s[k])
        out[k] = vals
    return out

def main():
    CSV_FILE = "employee.csv"
    ks = [32, 64, 256]
    repeats = 3

    for k in ks:
        seq_runs, avl_runs = [], []
        for r in range(1, repeats+1):
            print(f"\n=== k={k} | run={r}/{repeats} ===")
            sres, ares = run_once(k, r, CSV_FILE)
            seq_runs.append(sres)
            avl_runs.append(ares)

        # Agrega las muestras de las repeticiones y calcula medias
        from benchmark_compare import _mean
        seq_agg = agg(seq_runs)
        avl_agg = agg(avl_runs)

        seq_means = {
            "Insert": _mean(seq_agg.get("insert_ms", [])),
            "Search_present": _mean(seq_agg.get("search_present_ms", [])),
            "Search_absent": _mean(seq_agg.get("search_absent_ms", [])),
            "Range": _mean(seq_agg.get("range_ms", [])),
            "Remove": _mean(seq_agg.get("remove_ms", [])),
        }
        avl_means = {
            "Insert": _mean(avl_agg.get("insert_ms", [])),
            "Search_present": _mean(avl_agg.get("search_present_ms", [])),
            "Search_absent": _mean(avl_agg.get("search_absent_ms", [])),
            "Range": _mean(avl_agg.get("range_ms", [])),
            "Remove": _mean(avl_agg.get("remove_ms", [])),
        }

        # Guarda CSV comparativo
        rows = [{"system": "Sequential", **seq_means},
                {"system": "AVL", **avl_means}]
        csv_path = os.path.join(OUT_DIR, f"compare_perf_k{k}.csv")
        guardar_csv(rows, path=csv_path)

        # Gráfico por k
        if plt is not None:
            import matplotlib.pyplot as _plt
            ops = ["Insert", "Search_present", "Search_absent", "Range", "Remove"]
            xs = range(len(ops))
            width = 0.38
            seq_vals = [seq_means[o] for o in ops]
            avl_vals = [avl_means[o] for o in ops]
            _plt.figure(figsize=(9, 4.5))
            _plt.bar([x - width/2 for x in xs], seq_vals, width, label="Sequential")
            _plt.bar([x + width/2 for x in xs], avl_vals, width, label="AVL")
            _plt.xticks(list(xs), ["Insert", "Search (+)", "Search (–)", "Range", "Remove"])
            _plt.ylabel("Tiempo medio (ms)")
            _plt.title(f"Comparación promedio – k={k} (reps={repeats})")
            _plt.legend()
            _plt.tight_layout()
            out_png = os.path.join(OUT_DIR, f"compare_perf_k{k}.png")
            _plt.savefig(out_png, dpi=160)
            print(f"Gráfico guardado en: {out_png}")

if __name__ == "__main__":
    main()
