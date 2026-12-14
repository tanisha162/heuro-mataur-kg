from pathlib import Path
import json

from rdflib import Graph, Namespace, RDF, RDFS, XSD, Literal, URIRef
import networkx as nx
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
OUT = ROOT / "data" / "processed"

HEU = Namespace("https://heuro.example/ontology/")
DATA = Namespace("https://heuro.example/data/mataur/")


def load(name):
    return json.loads((PROCESSED / name).read_text(encoding="utf-8"))


def main():
    location = load("location.json")
    parcels = load("parcels.json")
    weather = load("weather.json")
    infrastructure = load("infrastructure.json")
    provenance = load("provenance.json")

    graph = Graph()
    graph.parse(ROOT / "ontology" / "mataur_ontology.ttl", format="turtle")

    village = DATA["village/118661"]
    graph.add((village, RDF.type, HEU["Village"]))
    graph.add((village, HEU["name"], Literal(location["village_name"])))
    graph.add((village, HEU["nameDevanagari"], Literal(location["village_name_devanagari"])))
    graph.add((village, HEU["lgdCode"], Literal(location["village_code"])))
    graph.add((village, HEU["latitude"], Literal(location["latitude"], datatype=XSD.decimal)))
    graph.add((village, HEU["longitude"], Literal(location["longitude"], datatype=XSD.decimal)))
    graph.add((village, HEU["recordedAreaHectares"], Literal(location["recorded_area_hectares"], datatype=XSD.decimal)))
    graph.add((village, HEU["provenanceStatus"], Literal(location["status"])))

    parcel_nodes = []
    parcel_owner_nodes = []
    for index, parcel in enumerate(parcels):
        node = DATA[f"parcel/{parcel['khasra']}"]
        parcel_nodes.append(node)
        graph.add((node, RDF.type, HEU["Parcel"]))
        graph.add((node, HEU["khasra"], Literal(parcel["khasra"])))
        graph.add((node, HEU["belongsToVillage"], village))
        graph.add((node, HEU["provenanceStatus"], Literal(parcel["status"])))
        if parcel.get("unique_gata_code"):
            graph.add((node, HEU["uniqueGataCode"], Literal(parcel["unique_gata_code"])))
        if parcel["khata_number"] is not None:
            graph.add((node, HEU["khataNumber"], Literal(parcel["khata_number"])))
        if parcel["parcel_area"] is not None:
            graph.add((node, HEU["area"], Literal(parcel["parcel_area"], datatype=XSD.decimal)))
        if parcel.get("parcel_area_unit"):
            graph.add((node, HEU["areaUnit"], Literal(parcel["parcel_area_unit"])))
        if parcel.get("record_type"):
            graph.add((node, HEU["recordType"], Literal(parcel["record_type"])))

        owner_names = parcel.get("owner_names", [])
        if not owner_names and parcel.get("owner_name"):
            owner_names = [parcel["owner_name"]]
        for owner_index, owner_name in enumerate(owner_names, start=1):
            owner = DATA[f"landholder/{parcel['khasra']}/{owner_index}"]
            graph.add((owner, RDF.type, HEU["Landholder"]))
            graph.add((owner, HEU["ownerName"], Literal(owner_name)))
            graph.add((owner, HEU["provenanceStatus"], Literal(parcel["status"])))
            graph.add((node, HEU["hasRecordedLandholder"], owner))
            parcel_owner_nodes.append((node, owner, owner_index, owner_name))

    nx_graph = nx.Graph()
    nx_graph.add_node(str(village), label="Mataur", type="Village")
    for node in parcel_nodes:
        nx_graph.add_node(str(node), label=str(node).split("/")[-1], type="Parcel")
        nx_graph.add_edge(str(village), str(node), relation="hasParcel")
    for parcel_node, owner_node, owner_index, owner_name in parcel_owner_nodes:
        nx_graph.add_node(
            str(owner_node),
            label=f"Holder {owner_index}",
            name=owner_name,
            type="Landholder",
        )
        nx_graph.add_edge(
            str(parcel_node),
            str(owner_node),
            relation="hasRecordedLandholder",
        )

    for index, item in enumerate(infrastructure):
        feature = DATA[f"infrastructure/{index}"]
        graph.add((feature, RDF.type, HEU[item["type"]]))
        graph.add((feature, HEU["nearVillage"], village))
        graph.add((feature, HEU["provenanceStatus"], Literal(item["status"])))
        if item.get("name"):
            graph.add((feature, HEU["name"], Literal(item["name"])))
        if item.get("ref"):
            graph.add((feature, HEU["ref"], Literal(item["ref"])))
        if item.get("latitude") is not None:
            graph.add((feature, HEU["latitude"], Literal(item["latitude"], datatype=XSD.decimal)))
        if item.get("longitude") is not None:
            graph.add((feature, HEU["longitude"], Literal(item["longitude"], datatype=XSD.decimal)))
        nx_graph.add_node(str(feature), label=item.get("name") or item["type"], type=item["type"])
        nx_graph.add_edge(str(village), str(feature), relation="near")

    for index, item in enumerate(weather):
        observation = DATA[f"weather/{item['date']}"]
        graph.add((observation, RDF.type, HEU["WeatherObservation"]))
        graph.add((observation, HEU["observedAtVillage"], village))
        graph.add((observation, HEU["date"], Literal(item["date"], datatype=XSD.date)))
        graph.add((observation, HEU["provenanceStatus"], Literal(item["status"])))
        for predicate, key, datatype in (
            ("temperature2mC", "temperature_2m_c", XSD.decimal),
            ("precipitationMm", "precipitation_mm", XSD.decimal),
            ("solarRadiationWm2", "solar_radiation_wm2", XSD.decimal),
        ):
            if item.get(key) is not None:
                graph.add((observation, HEU[predicate], Literal(item[key], datatype=datatype)))

    for index, item in enumerate(provenance):
        source = DATA[f"provenance/{index}"]
        graph.add((source, RDF.type, HEU["ProvenanceRecord"]))
        graph.add((source, HEU["dataset"], Literal(item["dataset"])))
        graph.add((source, HEU["rawFile"], Literal(item["raw_file"])))
        graph.add((source, HEU["provenanceStatus"], Literal(item["status"])))
        if item.get("source_url"):
            graph.add((source, HEU["sourceUrl"], Literal(item["source_url"])))

    turtle_path = OUT / "mataur_knowledge_graph.ttl"
    graph.serialize(destination=turtle_path, format="turtle")
    graphml_path = OUT / "mataur_networkx.graphml"
    nx.write_graphml(nx_graph, graphml_path)

    plt.figure(figsize=(10, 7))
    plot_nodes = list(nx_graph.nodes())[:201]
    plot_graph = nx_graph.subgraph(plot_nodes).copy()
    pos = nx.circular_layout(plot_graph)
    labels = nx.get_node_attributes(plot_graph, "label")
    nx.draw(plot_graph, pos, node_size=300, node_color="#90caf9", edge_color="#607d8b",
            with_labels=True, labels=labels, font_size=8)
    plot_path = OUT / "mataur_knowledge_graph.png"
    plt.savefig(plot_path, dpi=180)
    plt.close()
    print(json.dumps({
        "triples": len(graph),
        "networkx_nodes": nx_graph.number_of_nodes(),
        "networkx_edges": nx_graph.number_of_edges(),
        "outputs": [str(turtle_path), str(graphml_path), str(plot_path)],
    }, indent=2))


if __name__ == "__main__":
    main()
