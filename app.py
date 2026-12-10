from collections import deque
import csv
import heapq
import itertools
import os
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_FILENAME = "graf_rute_laundry_sumbersari_final.csv"
OUTLET_NODE = "N0"

def resolve_csv_path(filename: str) -> str:
    """Mencari file CSV di folder utama proyek atau di dalam subfolder data/."""
    candidates = [
        os.path.join(BASE_DIR, filename),
        os.path.join(BASE_DIR, "data", filename),
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    raise FileNotFoundError(
        f"File '{filename}' tidak ditemukan di folder proyek maupun subfolder 'data/'."
    )

def classify_node(code: str) -> str:
    """Mengklasifikasikan tipe node berdasarkan kode (N0, N1-N81, N82-N111)."""
    upper = code.upper()
    if upper == OUTLET_NODE:
        return "outlet"
    if upper.startswith("N") and upper[1:].isdigit():
        num = int(upper[1:])
        # return "pelanggan" if num >= 82 else "persimpangan"
        return "pelanggan" if num >= 14 else "persimpangan"
    return "persimpangan"


def load_graph_from_csv(filename: str = CSV_FILENAME):
    """
    Membaca graf dari file CSV berkolom:
    node, nama_node, tetangga_node, jarak_node
    """
    filepath = resolve_csv_path(filename)
    node_info = {}
    graph = {}
    min_edge_weight = float("inf")

    with open(filepath, mode="r", encoding="utf-8-sig", newline="") as f:
        sample = f.read(2048)
        f.seek(0)
        delimiter = ";" if sample.count(";") > sample.count(",") else ","
        reader = csv.DictReader(f, delimiter=delimiter)

        for row in reader:
            u = (row.get("node") or "").strip().upper()
            nama_u = (row.get("nama_node") or u).strip()
            v = (row.get("tetangga_node") or "").strip().upper()
            jarak_str = (row.get("jarak_node") or "").strip()

            if not u or not v or not jarak_str:
                continue

            weight = float(jarak_str.replace(",", "."))
            if weight < min_edge_weight:
                min_edge_weight = weight

            if u not in node_info:
                node_info[u] = {"nama": nama_u, "tipe": classify_node(u)}
                graph[u] = {}
            elif node_info[u]["nama"] == u and nama_u:
                node_info[u]["nama"] = nama_u

            if v not in node_info:
                node_info[v] = {"nama": v, "tipe": classify_node(v)}
                graph[v] = {}

            graph[u][v] = weight
            if u not in graph[v]:
                graph[v][u] = weight

    if not graph:
        raise ValueError("Dataset CSV kosong atau nama kolom tidak sesuai.")

    if min_edge_weight == float("inf"):
        min_edge_weight = 0.08

    #nilai heuristik
    bfs_hops = {}
    for start_node in graph:
        hops = {start_node: 0}
        queue = deque([start_node])
        while queue:
            curr = queue.popleft()
            for nxt in graph[curr]:
                if nxt not in hops:
                    hops[nxt] = hops[curr] + 1
                    queue.append(nxt)
        bfs_hops[start_node] = hops

    return node_info, graph, bfs_hops, min_edge_weight

#load dataset
NODE_INFO, GRAPH, BFS_HOPS, MIN_EDGE_WEIGHT = load_graph_from_csv()

def heuristic(node_a: str, node_b: str) -> float:
    """Menghitung nilai heuristik h(n) berbasis BFS."""
    if node_a == node_b:
        return 0.0
    hops = BFS_HOPS.get(node_a, {}).get(node_b, 0)
    return hops * MIN_EDGE_WEIGHT

def astar_shortest_path(start: str, goal: str) -> dict:
    """Mencari jalur terpendek menggunakan algoritma A* dengan f(n) = g(n) + h(n)."""
    if start == goal:
        return {
            "distance": 0.0,
            "path": [start],
            "h_start": 0.0,
            "nodes_expanded": 0,
            "trace": [],
        }

    h0 = heuristic(start, goal)
    open_heap = [(h0, 0.0, start, [start])]
    best_g = {start: 0.0}
    expanded_count = 0
    trace = []

    while open_heap:
        f_curr, g_curr, current, path = heapq.heappop(open_heap)

        if g_curr > best_g.get(current, float("inf")):
            continue

        h_curr = heuristic(current, goal)
        expanded_count += 1
        trace.append({
            "iter": expanded_count,
            "node": current,
            "node_name": NODE_INFO[current]["nama"],
            "g": round(g_curr, 3),
            "h": round(h_curr, 3),
            "f": round(f_curr, 3),
        })

        if current == goal:
            return {
                "distance": round(g_curr, 4),
                "path": path,
                "h_start": round(h0, 3),
                "nodes_expanded": expanded_count,
                "trace": trace,
            }

        for neighbor, weight in GRAPH.get(current, {}).items():
            tentative_g = g_curr + weight
            if tentative_g < best_g.get(neighbor, float("inf")):
                best_g[neighbor] = tentative_g
                f_score = tentative_g + heuristic(neighbor, goal)
                heapq.heappush(open_heap, (f_score, tentative_g, neighbor, path + [neighbor]))

    return {
        "distance": float("inf"),
        "path": [],
        "h_start": round(h0, 3),
        "nodes_expanded": expanded_count,
        "trace": trace,
    }

def solve_tsp_with_astar(selected_customers: list[str]) -> dict:
    customers = list(dict.fromkeys(selected_customers))
    points = [OUTLET_NODE] + customers

    dist_matrix = {p: {} for p in points}
    astar_matrix = {p: {} for p in points}

    for src in points:
        for dst in points:
            res = astar_shortest_path(src, dst)
            if res["distance"] == float("inf"):
                raise ValueError(f"Titik {dst} tidak terhubung dengan {src} pada graf.")
            dist_matrix[src][dst] = res["distance"]
            astar_matrix[src][dst] = res

    def route_cost(order: list[str]) -> float:
        full_tour = [OUTLET_NODE] + order + [OUTLET_NODE]
        return sum(dist_matrix[full_tour[i]][full_tour[i + 1]] for i in range(len(full_tour) - 1))

    naive_distance = route_cost(customers)

    if len(customers) <= 8:
        best_order = list(customers)
        best_distance = naive_distance
        for perm in itertools.permutations(customers):
            perm_list = list(perm)
            cost = route_cost(perm_list)
            if cost < best_distance:
                best_distance = cost
                best_order = perm_list
    else:
        unvisited = set(customers)
        curr = OUTLET_NODE
        best_order = []
        while unvisited:
            nxt = min(unvisited, key=lambda node: dist_matrix[curr][node])
            best_order.append(nxt)
            unvisited.remove(nxt)
            curr = nxt

        improved = True
        while improved:
            improved = False
            for i in range(len(best_order) - 1):
                for j in range(i + 1, len(best_order)):
                    candidate = best_order[:i] + best_order[i : j + 1][::-1] + best_order[j + 1 :]
                    if route_cost(candidate) + 1e-6 < route_cost(best_order):
                        best_order = candidate
                        improved = True
        best_distance = route_cost(best_order)

    final_stops = [OUTLET_NODE] + best_order + [OUTLET_NODE]
    segments = []
    total_nodes_expanded = 0
    intersection_map = {}

    for i in range(len(final_stops) - 1):
        u = final_stops[i]
        v = final_stops[i + 1]
        step_num = i + 1
        astar_res = astar_matrix[u][v]
        total_nodes_expanded += astar_res["nodes_expanded"]

        path_details = []
        for code in astar_res["path"]:
            info = NODE_INFO[code]
            path_details.append({
                "code": code,
                "name": info["nama"],
                "tipe": info["tipe"],
            })
            #mengupulkan node persimpangan yang dilalui rute
            if info["tipe"] == "persimpangan":
                if code not in intersection_map:
                    intersection_map[code] = {
                        "code": code,
                        "name": info["nama"],
                        "sessions": [],
                    }
                if step_num not in intersection_map[code]["sessions"]:
                    intersection_map[code]["sessions"].append(step_num)

        segments.append({
            "step": step_num,
            "from_code": u,
            "from_name": NODE_INFO[u]["nama"],
            "to_code": v,
            "to_name": NODE_INFO[v]["nama"],
            "distance_km": round(astar_res["distance"], 3),
            "h_start": astar_res["h_start"],
            "g_final": round(astar_res["distance"], 3),
            "f_final": round(astar_res["distance"], 3),
            "nodes_expanded": astar_res["nodes_expanded"],
            "path_nodes": astar_res["path"],
            "path_details": path_details,
            "astar_trace": astar_res["trace"],
        })

    saved_km = max(0.0, naive_distance - best_distance)
    saved_pct = (saved_km / naive_distance * 100) if naive_distance > 0 else 0.0

    return {
        "outlet": {"code": OUTLET_NODE, "name": NODE_INFO[OUTLET_NODE]["nama"]},
        "visit_sequence": [
            {"code": code, "name": NODE_INFO[code]["nama"], "is_outlet": code == OUTLET_NODE}
            for code in final_stops
        ],
        "segments": segments,
        "passed_intersections": list(intersection_map.values()),
        "total_distance_km": round(best_distance, 3),
        "naive_distance_km": round(naive_distance, 3),
        "saved_distance_km": round(saved_km, 3),
        "saved_percent": round(saved_pct, 1),
        "customer_count": len(best_order),
        "total_nodes_expanded": total_nodes_expanded,
        "method_used": "A* + Exact TSP" if len(customers) <= 8 else "A* + TSP (Nearest Neighbor & 2-Opt)",
    }

def get_customer_list():
    customers = [
        {"code": code, "nama": info["nama"]}
        for code, info in NODE_INFO.items()
        if info["tipe"] == "pelanggan"
    ]
    customers.sort(key=lambda item: int(item["code"][1:]) if item["code"][1:].isdigit() else item["code"])
    return customers

@app.route("/", methods=["GET"])
def index():
    return render_template(
        "index.html",
        outlet=NODE_INFO[OUTLET_NODE],
        customers=get_customer_list(),
    )

@app.route("/api/hitung-rute", methods=["POST"])
def hitung_rute():
    data = request.get_json(silent=True) or {}
    selected = data.get("locations", [])

    if not selected:
        return jsonify({"status": "error", "message": "Pilih minimal 1 lokasi pelanggan terlebih dahulu."}), 400

    valid_codes = {c["code"] for c in get_customer_list()}
    filtered = [code.upper() for code in selected if code.upper() in valid_codes]

    if not filtered:
        return jsonify({"status": "error", "message": "Kode lokasi pelanggan tidak valid."}), 400

    try:
        result = solve_tsp_with_astar(filtered)
        return jsonify({"status": "success", "data": result})
    except ValueError as err:
        return jsonify({"status": "error", "message": str(err)}), 400

if __name__ == "__main__":
    app.run(debug=True)