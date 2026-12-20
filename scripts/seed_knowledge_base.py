from pathlib import Path

from app import db_fixed as db


def parse(path: Path) -> list[tuple[str, str, str]]:
    entries = []
    for block in path.read_text(encoding="utf-8").split("\n## ")[1:]:
        title, separator, content = block.partition("\n")
        if separator and title.strip() and content.strip():
            entries.append((path.stem, title.strip(), content.strip()))
    return entries


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    knowledge_dir = root / "knowledge_base"
    paths = sorted(knowledge_dir.glob("*.md"))
    if not paths:
        raise FileNotFoundError(f"No Markdown files found in {knowledge_dir}")

    with db.connect() as connection:
        for path in paths:
            entries = parse(path)
            if not entries:
                raise ValueError(f"No '##' knowledge entries found in {path}")
            for section, title, content in entries:
                connection.execute(
                    """
                    INSERT INTO knowledge_base (section, title, content)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (section, title) DO UPDATE
                    SET content = excluded.content, updated_at = now()
                    """,
                    (section, title, content),
                )
            print(f"{path.stem}: loaded {len(entries)} entries")


if __name__ == "__main__":
    main()
