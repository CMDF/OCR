import math
import re
from collections import defaultdict

import networkx as nx


VALID_NODE_TYPES = [
    "doc_title", "paragraph_title", "section",
    "text", "abstract", "references", "sidebar_text",
    "display_formula", "algorithm",
    "table", "figure", "chart", "image",
    "formula_number", "page_number", "number", "footnote", "chart_title",
]
IGNORED_NODE_TYPES = ["header", "footer", "header_image", "footer_image", "seal"]


def load_and_transform_data(data: dict) -> list[dict]:
    transformed_results = []

    for page_info in data["pages"]:
        page_index = page_info["page_index"]
        boxes = page_info["boxes"]

        if not boxes:
            continue

        for i, box in enumerate(boxes):
            node = {
                "id": f"pg{page_index}_box{i}",
                "type": box["label"],
                "page": page_index,
                "bbox": [
                    box["coordinate"][0],
                    box["coordinate"][1],
                    box["coordinate"][2],
                    box["coordinate"][3],
                ],
            }

            if "text" in box:
                node["text"] = box["text"]
            if "ref_info" in box:
                node["ref_info"] = box["ref_info"]
            if "section_info" in box:
                node["section_info"] = box["section_info"]

            transformed_results.append(node)

    return transformed_results


def _get_node_center(node: dict) -> tuple[float, float]:
    bbox = node["bbox"]
    center_x = (bbox[0] + bbox[2]) / 2
    center_y = (bbox[1] + bbox[3]) / 2
    return center_x, center_y


def _get_distance(node1: dict, node2: dict) -> float:
    x1, y1 = _get_node_center(node1)
    x2, y2 = _get_node_center(node2)
    return math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2) + abs(node1["page"] - node2["page"])


def _add_sequence_edges(graph: nx.DiGraph, page_nodes: list) -> None:
    for i in range(len(page_nodes) - 1):
        node1 = page_nodes[i]
        node2 = page_nodes[i + 1]
        graph.add_edge(node1["id"], node2["id"], type="sequence")


def _add_hierarchical_edges(graph: nx.DiGraph, all_nodes: list) -> None:
    section_node_ids = list(range(1, 30))

    for sec_id in section_node_ids:
        graph.add_node(f"Section_{sec_id}", node_type="section")

    for node_id, attrs in graph.nodes(data=True):
        if "section_info" in attrs:
            target_section_node = f"Section_{int(float(attrs['section_info']))}"
            if graph.has_node(target_section_node):
                graph.add_edge(node_id, target_section_node, type="hierarchical")


def build_document_graph(processed_data: list[dict]) -> nx.DiGraph:
    G = nx.DiGraph()
    all_nodes = []
    for node_data in processed_data:
        if node_data["type"] in IGNORED_NODE_TYPES:
            continue

        node_attrs = node_data.copy()
        G.add_node(node_attrs["id"], node_type="doc_component", **node_attrs)
        all_nodes.append(node_attrs)

    nodes_by_page = defaultdict(list)
    for node in all_nodes:
        nodes_by_page[node["page"]].append(node)

    for page_num, page_nodes in nodes_by_page.items():
        _add_sequence_edges(G, page_nodes)

    _add_hierarchical_edges(G, all_nodes)

    return G


def find_target_with_name(scope_candidates: list, ref_item: dict, source: dict):
    candidate = []
    label_pattern = r"\b(Figure|Fig|Table|Formula|Algorithm|Chart|Equation|Eq)\s*\.?\s*\(?(\d+(\.\d+)?|[A-Za-z]+)\)?"
    label_pattern_1 = r"\b(\d+(\.\d+)?)\s*\.?\s*(Figure|Fig|Table|Formula|Algorithm|Chart|Equation|Eq)"
    equation_pattern = r"\b(Equation|Eq)\s*\.?\s*\(?\s*(\d+(\.\d+))\s*\)?"

    target_text = ref_item.get("figure_text", "")
    match = re.search(label_pattern, target_text, re.IGNORECASE)

    if not match:
        match = re.search(equation_pattern, target_text, re.IGNORECASE)

    if match:
        t_kind = match.group(1).lower()
        if t_kind == "fig":
            t_kind = "figure"
        if t_kind == "eq":
            t_kind = "equation"
        t_num = match.group(2)

        for target in scope_candidates:
            tm = re.search(label_pattern_1, target.get("text", ""), re.IGNORECASE)
            if not tm:
                tm = re.search(label_pattern, target.get("text", ""), re.IGNORECASE)
                if not tm:
                    tm = re.search(r"\(\s*(\d+)\s*\)", target.get("text", ""))
                    if tm:
                        tn = tm.group(1)
                        tk = "equation"
                else:
                    tk = tm.group(1).lower()
                    if tk == "fig":
                        tk = "figure"
                    tn = tm.group(2)
            else:
                tk = tm.group(3).lower()
                if tk == "fig":
                    tk = "figure"
                tn = tm.group(1)
            if tm:
                if t_kind == tk and t_num == tn:
                    candidate.append(target)
                    break

    if candidate:
        candidate.sort(key=lambda node: _get_distance(node, source))
        return candidate[0]
    else:
        return None


def create_reference_pairs(graph: nx.DiGraph) -> list[dict]:
    target_nodes_list = []
    source_nodes_list = []
    for node_id, attrs in graph.nodes(data=True):
        if attrs.get("type") in ["image", "table", "figure", "chart", "algorithm", "display_formula"]:
            node_data = attrs.copy()
            node_data["id"] = node_id
            target_nodes_list.append(node_data)
        if attrs.get("type") == "text":
            node_data = attrs.copy()
            node_data["id"] = node_id
            source_nodes_list.append(node_data)

    pairs = []

    for source_attrs in source_nodes_list:
        source_id = source_attrs.get("id")
        if "ref_info" not in source_attrs:
            continue

        for ref_item in source_attrs["ref_info"]:
            scope = []
            if ref_item["section_info"]:
                try:
                    section_node_id = f"Section_{int(float(ref_item.get('section_info')[0]))}"
                    if not graph.has_node(section_node_id):
                        scope = []
                    for u, v, data in graph.in_edges(section_node_id, data=True):
                        if data.get("type") == "hierarchical":
                            node_data = graph.nodes[u]
                            scope.append(node_data)
                except Exception:
                    scope = target_nodes_list

            best_match = find_target_with_name(scope, ref_item, source_attrs)

            if not best_match:
                best_match = find_target_with_name(target_nodes_list, ref_item, source_attrs)

            if best_match:
                pairs.append(
                    {
                        "source_id": source_id,
                        "page": source_attrs["page"],
                        "raw_text": ref_item["raw_text"],
                        "figure_text": ref_item["figure_text"],
                        "text_box": ref_item["text_box"],
                        "ref": best_match,
                    }
                )

    return pairs
