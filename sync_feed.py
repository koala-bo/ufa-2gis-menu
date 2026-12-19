import argparse
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.request import urlopen


SOURCE = (
    "https://eats-api.yumapos.ru/feed/koala.yumapos.ru/"
    "5bda0497-412d-4795-a91c-6f8275d81b01/file.xml"
)
CATEGORY_ORDER = (
    "пицца 25 см",
    "пицца 30 см",
    "пицца 33 см xl",
    "фирменная",
    "сладкие пиццы",
    "римская пицца",
    "мишка пицца",
)
SHORT_CATEGORY_ORDER = (
    "пицца 25 см",
    "салаты",
    "чебурелли стандартные",
    "чебурелли биг",
)
CATALOGS = {
    "full-ufa": (SOURCE, "file.xml", CATEGORY_ORDER),
    "short-all": (
        "https://eats-api.yumapos.ru/feed/koala.yumapos.ru/"
        "86b729f1-8adb-4399-ea3a-ab0c2a4c629e/file.xml",
        "menu-all.xml",
        SHORT_CATEGORY_ORDER,
    ),
    "short-ufa": (
        "https://eats-api.yumapos.ru/feed/koala.yumapos.ru/"
        "34411e56-9962-4039-9711-53c8e625df2c/file.xml",
        "menu-ufa.xml",
        SHORT_CATEGORY_ORDER,
    ),
}


def sort_feed(data, category_order=CATEGORY_ORDER):
    root = ET.fromstring(data)
    if root.tag != "yml_catalog":
        raise ValueError("The source is not a YML catalog")

    categories = root.find("./shop/categories")
    offers = root.find("./shop/offers")
    if categories is None or offers is None or not len(categories) or not len(offers):
        raise ValueError("Cannot publish an empty catalog")

    ranks = {name: index for index, name in enumerate(category_order)}
    category_nodes = sorted(
        categories.findall("category"),
        key=lambda node: ranks.get(
            " ".join((node.text or "").split()).casefold(), len(ranks)
        ),
    )
    new_ids = {
        node.attrib["id"]: str(index)
        for index, node in enumerate(category_nodes, start=1)
    }
    if len(new_ids) != len(category_nodes):
        raise ValueError("Duplicate category ID")

    for node in category_nodes:
        node.set("id", new_ids[node.attrib["id"]])
        if "parentId" in node.attrib:
            node.set("parentId", new_ids[node.attrib["parentId"]])
        categories.remove(node)
        categories.append(node)

    offer_nodes = offers.findall("offer")
    if not offer_nodes:
        raise ValueError("The catalog has no offers")
    for offer in offer_nodes:
        category = offer.find("categoryId")
        if category is None or category.text not in new_ids:
            raise ValueError(f"Unknown category for offer {offer.attrib.get('id')}")
        category.text = new_ids[category.text]
    for offer in sorted(offer_nodes, key=lambda node: int(node.findtext("categoryId"))):
        offers.remove(offer)
        offers.append(offer)

    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def main():
    parser = argparse.ArgumentParser(description="Publish a sorted Yuma menu.")
    parser.add_argument("catalog", nargs="?", choices=CATALOGS, default="full-ufa")
    args = parser.parse_args()
    source, filename, category_order = CATALOGS[args.catalog]
    with urlopen(source, timeout=30) as response:
        data = response.read()
    if re.search(rb"<!\s*(DOCTYPE|ENTITY)\b", data, re.IGNORECASE):
        raise ValueError("Unexpected XML declarations in the source")
    target = Path(__file__).with_name(filename)
    content = sort_feed(data, category_order)
    temporary = target.with_suffix(".tmp")
    temporary.write_bytes(content)
    temporary.replace(target)


if __name__ == "__main__":
    main()
