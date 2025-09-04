# Laboratorio 2: Sequential File vs AVL File

Este proyecto implementa y compara el rendimiento de dos estructuras de almacenamiento persistente en memoria secundaria: un **Archivo Secuencialmente Ordenado** y un **Archivo organizado como Árbol AVL**. El objetivo es evaluar su eficiencia en operaciones de inserción, búsqueda, eliminación y búsqueda por rango en un conjunto de registros de empleados.

---

### 📂 Estructura de Archivos

- `employee.csv`: Archivo de entrada con la información de los empleados.
- `sequential_file.py`: Implementación de la clase `SequentialFile`. Administra el archivo secuencialmente ordenado, incluyendo la gestión del área de desbordamiento (*overflow*) y la reconstrucción del archivo (*rebuild*).
- `AVL.py`: Implementación de la clase `AVLFile`. Administra un árbol AVL persistente en un archivo binario, incluyendo las rotaciones y la lista de nodos libres (*free list*).
- `prueba_avl.py`: Script de pruebas para validar el correcto funcionamiento del archivo AVL.
- `benchmark_seq.py`: Script para medir el rendimiento del `SequentialFile` y generar gráficos de barras. Permite experimentar con diferentes valores del parámetro `k`.
- `benchmark_avl.py`: Script para medir el rendimiento del `AVLFile`.
- `benchmark_compare.py`: Script que compara el rendimiento de ambos sistemas (`SequentialFile` y `AVLFile`), generando un gráfico comparativo y un archivo CSV con los resultados.
- `sweep_k_sequential.py`: Script para analizar el impacto del parámetro `k` en el rendimiento del archivo secuencial, generando múltiples gráficos y CSVs para distintos valores de `k`.
- `requirements.txt`: Lista de dependencias necesarias para ejecutar los scripts.

---

### 🚀 Orden de Ejecución

Para reproducir los resultados del laboratorio, sigue los pasos en el orden indicado:

#### 1. Instalación de dependencias
Instala la librería necesaria para la generación de gráficos:

```bash
pip install -r requirements.txt
```

#### 2. Validación de la implementación de AVL

Ejecuta el script de pruebas para verificar que el archivo AVL funciona correctamente:

```bash
python prueba_avl.py
```

#### 3. Evaluación de Desempeño (P3)
Para realizar la comparación principal de rendimiento utiliza:
```bash
python benchmark_compare.py
```

Para un análisis detallado del impacto de la variable `k` en el rendimiento del archivo secuencial, ejecuta:

```bash
python sweep_k_sequential.py
```
### 📁 Archivos Generados

Al ejecutar los scripts, se creará una carpeta llamada `out/` en la raíz del proyecto. Esta contendrá:

**Archivos de datos binarios**
- `employees_bench.dat`: Archivo binario creado por `benchmark_seq.py` para las pruebas del archivo secuencial.
- `avl_perf.bin`: Archivo binario creado por `benchmark_compare.py` para las pruebas del AVL.
- `avl_file_test2.bin`: Archivo binario temporal creado por `prueba_avl.py` durante las validaciones.
- Archivos con nombres como `employees_kXX_runX.dat` y `avl_perf_TIMESTAMP.bin`, generados por `sweep_k_sequential.py` en cada iteración de prueba.

**Gráficos y datos de rendimiento**
- `compare_perf.csv`: Archivo CSV con los tiempos de ejecución promedio de cada operación en ambos sistemas, generado por `benchmark_compare.py`.
- `compare_perf.png`: Gráfico de barras que compara directamente el rendimiento de `SequentialFile` y `AVLFile`.
- Archivos con nombres como `compare_perf_kXX.csv` y `compare_perf_kXX.png`, generados por `sweep_k_sequential.py` para cada valor de `k` evaluado.
