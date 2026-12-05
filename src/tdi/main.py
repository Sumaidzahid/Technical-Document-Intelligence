
import argparse
from pathlib import Path
import sys
import yaml

try:
    from .pdf_extractor import extract_dataset
    from .metadata import metadata_retrieval
except ImportError:
    from pdf_extractor import extract_dataset
    from metadata import metadata_retrieval

PROJECT_ROOT = Path(__file__).resolve().parents[2]

def _load_config():
    """Load project configuration from settings.yaml."""

    config_path = PROJECT_ROOT / "config" / "settings.yaml"

    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    with config_path.open("r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    if not isinstance(config, dict):
        raise ValueError("Invalid configuration file.")

    return config


def _project_info(config, debug: bool = False):
    dataset_dir = PROJECT_ROOT / config["paths"]["dataset"]
    if debug:
        print(f"Project root: {PROJECT_ROOT}")
        print("Dataset Path [FOUND!]:")

    for category in config["dataset"]["categories"]:
        category_dir = dataset_dir / category

        if not category_dir.exists():
            raise FileNotFoundError(f"Category directory not found: {category_dir}")

    summary = extract_dataset(dataset_dir=dataset_dir, categories=config["dataset"]["categories"], project_root=PROJECT_ROOT, debug=debug)
    output_dir = summary.get("output_directory")

    if not isinstance(output_dir, (str, Path)):
        raise ValueError("Dataset extraction did not provide a valid output directory")

    output_dir = Path(output_dir)
    return output_dir


def main(debug: bool = False):
    """Application entry point."""
    print(f"debug is {debug}")
    try:
        config = _load_config()
        project = config["project"]

        if debug:
            print("=" * 50)
            print(project["name"])
            print(f"Version: {project['version']}")
            print(f"Author: {project['author']}")
            print("=" * 50)

        output_dir = _project_info(config, debug=debug)
        documents = metadata_retrieval(metadata_dir = output_dir, categories=config["dataset"]["categories"])
        if debug:
            print(f"MetaData retrieved: {len(documents)}\n")
        # sections = sec_ret(pdf_path: , search_term: )


    except (FileNotFoundError, ValueError, KeyError, TypeError, yaml.YAMLError) as error:
        if debug:
            print(f"\n[ERROR] {error}")
        sys.exit(1)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Display progress and diagnostic messages.",
    )
    args = parser.parse_args()
    if len(sys.argv) == 1:
        choice = input("Type 'debug' or press Enter for normal: ").strip().lower()
        debug_mode = (choice == "debug")
    else:
        debug_mode = args.debug

    main(debug=debug_mode)
