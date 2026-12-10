"""Run the simulated campaign on localhost."""

import argparse
from pathlib import Path

from dotenv import load_dotenv

from marico import DEFAULT_BOOK, create_app


def main():
    load_dotenv(Path(__file__).with_name(".env"), override=False, interpolate=False)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", help="Path for a persistent demo database. Use a new path for a fresh run.")
    parser.add_argument("--workbook", default=DEFAULT_BOOK, help="Path to the supplied synthetic workbook.")
    parser.add_argument("--local-models", help="Directory containing downloaded Whisper and Piper models.")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    try:
        app = create_app(workbook=args.workbook, database=args.db, local_models=args.local_models)
    except (FileNotFoundError, ValueError) as exc:
        parser.error(str(exc))
    app.run(host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
