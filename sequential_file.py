import os
import struct
import csv

class Employee:
    FORMAT = "=i30si20s20s20sf10s"
    SIZE   = struct.calcsize(FORMAT)

    def __init__(self, emp_id, name, age, country, dept, pos, salary, join_date, deleted=False):
        self.emp_id = emp_id
        self.name = name
        self.age = age
        self.country = country
        self.department = dept
        self.position = pos
        self.salary = salary
        self.join_date = join_date
        self.deleted = deleted

    def pack(self) -> bytes:
        return struct.pack(
            self.FORMAT,
            self.emp_id,
            self.name.encode("utf-8", errors="ignore").ljust(30, b" "),   # rellena a 30
            self.age,
            self.country.encode("utf-8", errors="ignore").ljust(20, b" "),
            self.department.encode("utf-8", errors="ignore").ljust(20, b" "),
            self.position.encode("utf-8", errors="ignore").ljust(20, b" "),
            float(self.salary),
            self.join_date.encode("utf-8", errors="ignore").ljust(10, b" ")
        )

    @staticmethod
    def unpack(data: bytes) -> "Employee":
        f = struct.unpack(Employee.FORMAT, data)
        return Employee(
            f[0],
            f[1].decode("utf-8", errors="ignore").strip(),
            f[2],
            f[3].decode("utf-8", errors="ignore").strip(),
            f[4].decode("utf-8", errors="ignore").strip(),
            f[5].decode("utf-8", errors="ignore").strip(),
            f[6],
            f[7].decode("utf-8", errors="ignore").strip(),
        )

    def __repr__(self):
        return (f"Employee({self.emp_id}, {self.name}, {self.age}, {self.country}, "
                f"{self.department}, {self.position}, {self.salary}, {self.join_date}, "
                f"deleted={self.deleted})")


# Archivo Secuencial Ordenado + Overflow
class SequentialFile:
    def __init__(self, filename: str, k: int = 64):
        self.filename = filename
        self.overflow = []
        self.k = k

    def load_csv(self, csv_file: str) -> None:
        # Lee employee.csv, ordena por ID y crea el binario
        records = []
        with open(csv_file, newline='', encoding="utf-8") as f:
            try:
                dialect = csv.Sniffer().sniff(f.read(2048))
                f.seek(0);
                reader = csv.DictReader(f, dialect=dialect)
            except csv.Error:
                f.seek(0);
                reader = csv.DictReader(f, delimiter=";")

            for row in reader:
                records.append(Employee(
                    int(row["Employee_ID"]),
                    row["Employee_Name"],
                    int(row["Age"]),
                    row["Country"],
                    row["Department"],
                    row["Position"],
                    float(row["Salary"]),
                    row["Joining_Date"]
                ))
        records.sort(key=lambda e: e.emp_id)
        with open(self.filename, "wb") as binf:
            for emp in records:
                binf.write(emp.pack())

    # Insertar en overflow
    def insert(self, emp: Employee) -> None:
        # Validaciones
        if emp.emp_id <= 0:
            raise ValueError(f"Employee_ID inválido (<=0): {emp.emp_id}")

        if self.search(emp.emp_id) is not None:
            raise ValueError(f"Employee_ID duplicado: {emp.emp_id}")

        abs_id = abs(emp.emp_id)
        for i, em in enumerate(self.overflow):
            if abs(getattr(em, "emp_id", 0)) == abs_id and (em.emp_id < 0 or getattr(em, "deleted", False)):
                self.overflow[i] = Employee(
                    emp.emp_id, emp.name, emp.age, emp.country,
                    emp.department, emp.position, emp.salary, emp.join_date,
                    deleted=False
                )
                return

        self.overflow.append(emp)
        if len(self.overflow) >= self.k:
            self._rebuild()

    # Búsqueda SECUENCIAL
    def search(self, emp_id: int) -> Employee | None:
        if emp_id < 0:
            return None

        if os.path.exists(self.filename):
            with open(self.filename, "rb") as f:
                while True:
                    b = f.read(Employee.SIZE)
                    if not b:
                        break
                    em = Employee.unpack(b)
                    if em.emp_id < 0:
                        continue
                    if em.emp_id == emp_id:
                        return em
                    if em.emp_id > emp_id:
                        break

        for em in self.overflow:
            if em.emp_id < 0:
                continue
            if em.emp_id == emp_id:
                return em
        return None

    # Eliminación lógica por Employee_ID
    def remove(self, emp_id: int) -> bool:

        if emp_id < 0:
            return False  # IDs negativos son marcas internas

        # Buscar en disck
        if os.path.exists(self.filename) and os.path.getsize(self.filename) > 0:
            with open(self.filename, "rb+") as f:
                pos = 0
                while True:
                    b = f.read(Employee.SIZE)
                    if not b or len(b) < Employee.SIZE:
                        break
                    em = Employee.unpack(b)
                    if abs(em.emp_id) == emp_id:
                        if em.emp_id < 0:
                            return False
                        f.seek(pos)
                        f.write(struct.pack("=i", -abs(emp_id)))
                        return True
                    pos += Employee.SIZE

        # Buscar en overflow
        for i, em in enumerate(self.overflow):
            if abs(em.emp_id) == emp_id:
                if em.emp_id < 0 or getattr(em, "deleted", False):
                    return False
                tomb = Employee(
                    -abs(em.emp_id), em.name, em.age, em.country,
                    em.department, em.position, em.salary, em.join_date,
                    deleted=True
                )
                self.overflow[i] = tomb
                return True

        return False


    #  Búsqueda por rango
    def rangeSearch(self, init_key: int, end_key: int) -> list[Employee]:

        lo, hi = (init_key, end_key) if init_key <= end_key else (end_key, init_key)
        result: list[Employee] = []

        # recorrer base
        if os.path.exists(self.filename) and os.path.getsize(self.filename) > 0:
            with open(self.filename, "rb") as f:
                while True:
                    b = f.read(Employee.SIZE)
                    if not b or len(b) < Employee.SIZE:
                        break
                    em = Employee.unpack(b)
                    if em.emp_id < 0:
                        continue
                    if em.emp_id > hi:
                        break
                    if lo <= em.emp_id <= hi:
                        result.append(em)

        #recorrer overflow
        for em in self.overflow:
            if em.emp_id < 0:
                continue
            if lo <= em.emp_id <= hi:
                result.append(em)

        result.sort(key=lambda e: e.emp_id)
        return result

    # Mezclar base + overflow
    def _rebuild(self) -> None:
        records = []
        if os.path.exists(self.filename):
            with open(self.filename, "rb") as f:
                while True:
                    b = f.read(Employee.SIZE)
                    if not b or len(b) < Employee.SIZE:
                        break
                    em = Employee.unpack(b)
                    if em.emp_id > 0:
                        records.append(em)
        # añadir overflow acumulado
        records.extend(em for em in self.overflow if em.emp_id > 0 and not getattr(em, "deleted", False))
        # ordenar por Employee_ID
        records.sort(key=lambda e: e.emp_id)
        with open(self.filename, "wb") as f:
            for emp in records:
                f.write(emp.pack())
        self.overflow.clear()

# Helpers de impresión

def _clip(s: str, w: int) -> str:
    return (s[: w - 1] + "…") if len(s) > w else s

def _hr(title: str | None = None):
    line = "─" * 92
    if title:
        print("\n" + line)
        print(f"{title}")
    print(line)

def _pp_emp_row(e: Employee) -> str:
    return (
        f"{e.emp_id:>10} | "
        f"{_clip(e.name, 22):<22} | "
        f"{e.age:>3} | "
        f"{_clip(e.country, 12):<12} | "
        f"{_clip(e.department, 14):<14} | "
        f"{_clip(e.position, 14):<14} | "
        f"{e.salary:>9.2f} | "
        f"{e.join_date:<10}"
    )

def print_table(employees: list[Employee], title: str = ""):
    if title:
        _hr(title)
    header = (
        " Employee_ID | Name                   | Age | Country      | Department     | Position        |    Salary | Joining_Date"
    )
    print(header)
    print("-" * len(header))
    if not employees:
        print("  (sin resultados)")
        return
    for e in employees:
        print(" " + _pp_emp_row(e))

def print_check(desc: str, ok: bool, extra: str = ""):
    tick = "✅" if ok else "❌"
    print(f"{tick} {desc}{(' -> ' + extra) if extra else ''}")

# Demo
if __name__ == "__main__":
    DATA_FILE = "employees.dat"
    CSV_FILE  = "employee.csv"
    K_OVERFLOW = 3

    sf = SequentialFile(DATA_FILE, k=K_OVERFLOW)

    if not os.path.exists(sf.filename) or os.path.getsize(sf.filename) == 0:
        _hr("Inicialización")
        print("Creando base desde CSV…")
        sf.load_csv(CSV_FILE)

    def next_start_id(path: str) -> int:
        if not os.path.exists(path) or os.path.getsize(path) == 0:
            return 1
        n = os.path.getsize(path) // Employee.SIZE
        with open(path, "rb") as f:
            f.seek((n - 1) * Employee.SIZE)
            last = Employee.unpack(f.read(Employee.SIZE))
            base = abs(last.emp_id)
            return base + 100000

    start_id = next_start_id(sf.filename)

    # 1) INSERT: 3 inserts para forzar rebuild (k=3)
    e0 = Employee(start_id,   "Nuevo0", 25, "Peru", "IT", "Dev", 2500.0, "01/01/2025")
    e1 = Employee(start_id+1, "Nuevo1", 26, "Peru", "IT", "Dev", 2600.0, "01/02/2025")
    e2 = Employee(start_id+2, "Nuevo2", 27, "Peru", "IT", "Dev", 2700.0, "01/03/2025")

    _hr("Inserciones (forzando rebuild con k=3)")
    sf.insert(e0)  # queda en overflow
    r = sf.search(e0.emp_id)
    print_check(f"search({e0.emp_id}) (esperado en OVERFLOW)", r is not None)
    if r: print_table([r])

    sf.insert(e1)
    sf.insert(e2)  # dispara _rebuild()

    r1 = sf.search(e1.emp_id)
    r2 = sf.search(e2.emp_id)
    print_check(f"search({e1.emp_id}) [post-rebuild]", r1 is not None)
    print_check(f"search({e2.emp_id}) [post-rebuild]", r2 is not None)
    print_table([x for x in [r1, r2] if x], title="Registros insertados y ya en BASE")

    # 2) RANGE SEARCH
    lo, hi = start_id, start_id + 5
    rango = sf.rangeSearch(lo, hi)
    print_table(rango, title=f"rangeSearch({lo}, {hi})")

    # 3) REMOVE en BASE y en OVERFLOW
    _hr("Eliminaciones lógicas (tombstones)")
    ok = sf.remove(e1.emp_id)
    print_check(f"remove({e1.emp_id}) en base", ok)
    r1_after = sf.search(e1.emp_id)
    print_check("search tras remove (esperado None)", r1_after is None)

    e3 = Employee(start_id + 3, "Nuevo3", 28, "Peru", "IT", "Dev", 2800.0, "01/04/2025")
    sf.insert(e3)
    r3_before = sf.search(e3.emp_id)
    print_check(f"search({e3.emp_id}) en overflow (previo a remove)", r3_before is not None)
    orig_id_e3 = e3.emp_id
    ok2 = sf.remove(orig_id_e3)
    print_check(f"remove({orig_id_e3}) en overflow", ok2)
    r3_after = sf.search(orig_id_e3)
    print_check("search tras remove en overflow (esperado None)", r3_after is None)

    rango2 = sf.rangeSearch(lo, hi)
    print_table(rango2, title=f"rangeSearch({lo}, {hi}) tras deletes")

    # 4) REBUILD MANUAL
    _hr("Compactación (rebuild manual)")
    sf._rebuild()
    print_check("search eliminado en base (debe seguir None)", sf.search(e1.emp_id) is None)
    rango3 = sf.rangeSearch(lo, hi)
    print_table(rango3, title=f"rangeSearch({lo}, {hi}) tras rebuild")
