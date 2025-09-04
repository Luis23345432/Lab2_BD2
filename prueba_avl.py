import os
import csv
import time
import traceback
import struct

from AVL import Employee, AVLFile, EMP_SIZE

# Configuración
CSV_PATH = "employee.csv"
AVL_BIN  = "avl_file_test2.bin"

HEADER_FMT = "<ii"
HEADER_SIZE = struct.calcsize(HEADER_FMT)
NODE_HDR_FMT = "<iiii"
NODE_HDR_SIZE = struct.calcsize(NODE_HDR_FMT)
NODE_SIZE = NODE_HDR_SIZE + EMP_SIZE
FREE_KEY = -1

# Helper
def _detect_delim(csv_path):
    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        sample = f.read(2048)
        return max([",", ";", "\t", "|"], key=lambda c: sample.count(c))

def _read_some_ids_from_csv(csv_path, k=3):

    ids = []
    delim = _detect_delim(csv_path)
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f, delimiter=delim)
        headers = next(reader)
        headers_norm = ["".join(ch for ch in h.lower() if ch.isalnum()) for h in headers]
        cand = ["employeeid", "employee_id", "employee id", "id", "empid", "emp_id"]
        cand_norm = ["".join(ch for ch in c.lower() if ch.isalnum()) for c in cand]
        try:
            id_idx = next(i for i, h in enumerate(headers_norm) if h in set(cand_norm))
        except StopIteration:
            raise KeyError(f"No se encontró una columna de ID. Encabezados: {headers}")

        rows = list(reader)
        take = rows[:k] + rows[-k:] if len(rows) >= k else rows
        for r in take:
            try:
                ids.append(int(r[id_idx]))
            except Exception:
                continue

    ids = sorted(list(dict.fromkeys(ids)))
    non_exist = (max(ids) + 10_000) if ids else 99_999_999
    return ids, non_exist

def print_emp(prefix, emp):
    if emp is None:
        print(f"{prefix}: None")
    else:
        print(
            f"{prefix}: Employee({emp.employee_id}, {emp.employee_name}, "
            f"{emp.age}, {emp.country}, {emp.department}, {emp.position}, "
            f"{emp.salary}, {emp.joining_date})"
        )

def _file_info_avl(path):
    if not os.path.exists(path):
        print(f"[INFO] AVL: no existe {path}")
        return
    size = os.path.getsize(path)
    if size < HEADER_SIZE:
        print(f"[INFO] AVL: size={size}B (menor que HEADER)")
        return
    nodes = (size - HEADER_SIZE) // NODE_SIZE
    with open(path, "rb") as f:
        f.seek(0)
        root, free_head = struct.unpack(HEADER_FMT, f.read(HEADER_SIZE))
    print(f"[INFO] AVL: size={size}B ({size/1_048_576:.2f} MB), nodes={nodes}, NODE_SIZE={NODE_SIZE}, root={root}, free_head={free_head}")

def _assert_sorted_by_id(employees):
    ok = all(employees[i].employee_id <= employees[i+1].employee_id for i in range(len(employees)-1))
    if not ok:
        raise AssertionError("range_search no devolvió IDs en orden no-decreciente.")
    return ok

def _count_nodes(path):
    if not os.path.exists(path):
        return 0
    size = os.path.getsize(path)
    if size < HEADER_SIZE:
        return 0
    return (size - HEADER_SIZE) // NODE_SIZE

def _read_header(path):
    with open(path, "rb") as f:
        f.seek(0)
        return struct.unpack(HEADER_FMT, f.read(HEADER_SIZE))  # (root, free_head)

def _read_node_header(path, idx):
    with open(path, "rb") as f:
        f.seek(HEADER_SIZE + idx * NODE_SIZE)
        hdr = f.read(NODE_HDR_SIZE)
        if len(hdr) != NODE_HDR_SIZE:
            return None
        return struct.unpack(NODE_HDR_FMT, hdr)  # (key, left, right, height)

def _free_list_len(path, max_iter=1_000_000):
    if not os.path.exists(path):
        return 0
    root, free_head = _read_header(path)
    seen = set()
    count = 0
    cur = free_head
    with open(path, "rb") as f:
        while cur >= 0 and count < max_iter:
            if cur in seen:
                print("[WARN] ciclo detectado en free list; deteniendo conteo.")
                break
            seen.add(cur)
            f.seek(HEADER_SIZE + cur * NODE_SIZE)
            key, left, right, height = struct.unpack(NODE_HDR_FMT, f.read(NODE_HDR_SIZE))
            if key != FREE_KEY:
                print(f"[WARN] nodo en free list con key != -1 (idx {cur}, key {key}).")
                break
            count += 1
            cur = left
    return count

# Pruebas Archivo AVL
def test_avl(csv_path):
    print("\n=== PRUEBAS: Archivo AVL ===")

    avl_exists = os.path.exists(AVL_BIN)
    avl = AVLFile(AVL_BIN)

    if not avl_exists:
        print("[INFO] AVL no existe → construyendo desde CSV (una sola vez)")
        try:
            t0 = time.time()
            info = avl.build_from_csv(csv_path)  # Solo cuando no existe
            t1 = time.time()
            print(f"[OK] build_from_csv() → AVL creado e insertado en {t1 - t0:.3f}s")
            print(f"[INFO] Delimitador detectado: {info['delimiter']}")
            print(f"[INFO] Headers mapeados: {info['headers_detected']}")
            print(f"[INFO] Registros insertados: {info['count']}")
        except Exception:
            print("[ERROR] Durante build_from_csv (primera creación):")
            traceback.print_exc()
            _file_info_avl(AVL_BIN)
            return
    else:
        print("[INFO] AVL ya existe → se reutiliza, sin rebuild")

    _file_info_avl(AVL_BIN)

    # IDs de prueba
    ids, non_exist = _read_some_ids_from_csv(csv_path, k=3)
    print(f"[INFO] IDs de prueba (existentes): {ids[:6]} ... (total {len(ids)})")
    print(f"[INFO] ID inexistente de prueba: {non_exist}")

    # Búsquedas cronometradas
    for key in ids[:3]:
        t0 = time.time()
        emp = avl.search(key)
        t1 = time.time()
        print_emp(f"AVL.search({key}) [{(t1 - t0)*1000:.2f} ms]", emp)

    t0 = time.time()
    not_found = avl.search(non_exist)
    t1 = time.time()
    print_emp(f"AVL.search({non_exist}) [{(t1 - t0)*1000:.2f} ms]", not_found)

    # Inserción (nueva) + intento de duplicado
    try:
        t0 = time.time()
        new_emp = Employee(8_888_888, "AVL Nuevo", 33, "Peru", "Data", "Eng", 4500.0, "15/03/2025")
        avl.insert(new_emp)
        t1 = time.time()
        print(f"[OK] AVL.insert(8888888) en {(t1 - t0)*1000:.2f} ms")
        _file_info_avl(AVL_BIN)
    except Exception:
        print("[ERROR] Durante AVL.insert(8888888):")
        traceback.print_exc()

    # Verifica que esté insertado
    e1 = avl.search(8_888_888)
    print_emp("AVL.search(8888888)", e1)

    # Intento de "actualizar" con el mismo ID
    try:
        dup = Employee(8_888_888, "AVL Nuevo Edit", 34, "Peru", "Data", "Sr Eng", 7000.0, "16/03/2025")
        avl.insert(dup)  # ahora la inserción rechaza duplicados (imprime error)
        e2 = avl.search(8_888_888)
        print_emp("AVL.search(8888888) tras intento duplicado", e2)
        if e1 and e2:
            assert e2.employee_name == e1.employee_name and e2.salary == e1.salary, \
                "❌ ERROR: la inserción duplicada modificó el registro y NO debería."
        print("[OK] Inserción duplicada fue rechazada y no alteró el registro existente.")
    except Exception:
        print("[ERROR] Durante inserción duplicada de 8888888:")
        traceback.print_exc()

    #Búsqueda por rango
    try:
        if ids:
            lo = ids[0]
            hi = ids[-1]
            t0 = time.time()
            res = avl.range_search(lo, hi)
            t1 = time.time()
            print(f"[OK] range_search({lo}, {hi}) -> {len(res)} elems [{(t1 - t0)*1000:.2f} ms]")
            if res:
                print(f"  primeros: {[e.employee_id for e in res[:5]]} ... ultimos: {[e.employee_id for e in res[-5:]]}")
            _assert_sorted_by_id(res)
        else:
            print("[WARN] No hay IDs en CSV para probar range_search.")
    except Exception:
        print("[ERROR] Durante range_search(lo, hi):")
        traceback.print_exc()

    # Medición previa para pruebas de free list
    size_before = os.path.getsize(AVL_BIN)
    nodes_before = _count_nodes(AVL_BIN)
    _, free_head_before = _read_header(AVL_BIN)
    freelist_len_before = _free_list_len(AVL_BIN)
    print(f"[INFO] Antes de deletes: size={size_before}, nodes={nodes_before}, free_head={free_head_before}, free_list_len={freelist_len_before}")

    # Eliminación
    try:
        # (A) eliminar inexistente
        ok = avl.delete(non_exist)
        print(f"[OK] delete({non_exist}) inexistente -> {ok} (esperado False)")

        # (B) aseguramos un caso de 2 hijos:
        for k in (7_777_776, 7_777_777, 7_777_778):
            avl.insert(Employee(k, f"aux-{k}", 20, "PE", "Tmp", "Tmp", 1.0, "01/01/2025"))
        print_emp("check 7777777", avl.search(7_777_777))

        ok = avl.delete(7_777_777)
        print(f"[OK] delete(7777777) (dos hijos) -> {ok}")
        print_emp("buscar 7777777", avl.search(7_777_777))

        # (C) borrar hojas
        ok_leaf1 = avl.delete(7_777_776)
        ok_leaf2 = avl.delete(7_777_778)
        print(f"[OK] delete(7777776) -> {ok_leaf1}, delete(7777778) -> {ok_leaf2}")

        # (D) borrar un ID real del CSV
        if ids:
            victim = ids[len(ids)//2]  # uno "del medio"
            before = avl.search(victim)
            ok = avl.delete(victim)
            after = avl.search(victim)
            print_emp(f"antes delete({victim})", before)
            print(f"[OK] delete({victim}) -> {ok}")
            print_emp(f"despues delete({victim})", after)
        else:
            print("[WARN] No hay IDs del CSV para probar delete(real).")

        _file_info_avl(AVL_BIN)
    except Exception:
        print("[ERROR] Durante delete():")
        traceback.print_exc()

    # nueva medicion
    size_mid = os.path.getsize(AVL_BIN)
    nodes_mid = _count_nodes(AVL_BIN)
    _, free_head_mid = _read_header(AVL_BIN)
    freelist_len_mid = _free_list_len(AVL_BIN)
    print(f"[INFO] Tras deletes: size={size_mid}, nodes={nodes_mid}, free_head={free_head_mid}, free_list_len={freelist_len_mid}")
    if freelist_len_mid <= freelist_len_before:
        print("[WARN] La longitud de la free list no aumentó como se esperaba; puede depender de la estructura/rotaciones.")

    # Reutilización de espacio: insertar N nuevos y verificar que NO crece el archivo
    try:
        N = max(1, freelist_len_mid - freelist_len_before)  # cuantos huecos nuevos detectamos
        if N == 0:
            print("[INFO] No se detectaron huecos nuevos; forzaremos 3 deletes controlados para probar reutilización.")
            keys_force = [9_000_001, 9_000_002, 9_000_003]
            for k in keys_force:
                avl.insert(Employee(k, f"force-{k}", 25, "PE", "Tmp", "Tmp", 1.0, "02/02/2025"))
            for k in keys_force:
                avl.delete(k)
            freelist_len_mid = _free_list_len(AVL_BIN)
            N = min(3, freelist_len_mid)

        size_before_reuse = os.path.getsize(AVL_BIN)
        root_before_reuse, fh_before_reuse = _read_header(AVL_BIN)

        new_keys = [9_999_000 + i for i in range(N)]
        for i, k in enumerate(new_keys):
            avl.insert(Employee(k, f"reuse-{k}", 26, "PE", "Tmp", "Tmp", 2.0, "03/03/2025"))

        size_after_reuse = os.path.getsize(AVL_BIN)
        root_after_reuse, fh_after_reuse = _read_header(AVL_BIN)
        freelist_len_after = _free_list_len(AVL_BIN)

        print(f"[OK] Reutilización: insertamos {N} registros nuevos.")
        print(f"      size antes={size_before_reuse}, después={size_after_reuse} (esperado: igual si hubo huecos suficientes)")
        print(f"      free_head antes={fh_before_reuse}, después={fh_after_reuse}")
        print(f"      free list len antes={freelist_len_mid}, después={freelist_len_after}")

        if size_after_reuse > size_before_reuse and freelist_len_mid > 0:
            print("❌ ERROR: El archivo creció a pesar de que había nodos libres disponibles.")
        else:
            print("[OK] Inserciones reutilizaron huecos correctamente (o no había huecos disponibles).")

    except Exception:
        print("[ERROR] Durante prueba de reutilización de espacio:")
        traceback.print_exc()

    # range_search tras deletes/insert
    try:
        if ids:
            lo = min(ids[0], 7_777_776, 8_888_888)
            hi = max(ids[-1], 7_777_778, 8_888_888)
            res2 = avl.range_search(lo, hi)
            _assert_sorted_by_id(res2)
            print(f"[OK] range_search({lo}, {hi}) post-deletes/insert-reuse -> {len(res2)} elems")
        else:
            print("[WARN] Sin IDs para range post-deletes.")
    except Exception:
        print("[ERROR] Durante range_search post-deletes:")
        traceback.print_exc()


if __name__ == "__main__":
    if not os.path.exists(CSV_PATH):
        raise FileNotFoundError(f"No se encontró el CSV en: {CSV_PATH}")
    test_avl(CSV_PATH)
    print("\n=== PRUEBAS COMPLETADAS ===")
