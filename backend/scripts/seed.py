"""Seed script for demo notebook."""

import uuid

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Chunk, Notebook, Source, User
from app.services.ingestion.chunker import chunk_text, count_tokens, count_words

DEV_USER_EMAIL = "dev@local"

DEMO_TEXT = """
# Introduction to Machine Learning

Machine learning is a subset of artificial intelligence that enables systems to learn
and improve from experience without being explicitly programmed.

## Supervised Learning

Supervised learning uses labeled training data to learn a mapping from inputs to outputs.
Common algorithms include linear regression, decision trees, and neural networks.

## Unsupervised Learning

Unsupervised learning finds hidden patterns in data without labeled examples.
Clustering and dimensionality reduction are typical unsupervised tasks.

## Key Applications

- Image recognition and computer vision
- Natural language processing and chatbots
- Recommendation systems for e-commerce
- Medical diagnosis and drug discovery

## Conclusion

Machine learning continues to transform industries by automating pattern recognition
and decision-making at scale.
"""


def seed():
    engine = create_engine(settings.database_url_sync)
    with Session(engine) as db:
        user = db.query(User).filter(User.email == DEV_USER_EMAIL).first()
        if not user:
            user = User(email=DEV_USER_EMAIL, name="Developer")
            db.add(user)
            db.flush()

        notebook = Notebook(
            user_id=user.id,
            title="ML Basics Demo",
            description="Demo notebook with sample content",
        )
        db.add(notebook)
        db.flush()

        chunks_data = chunk_text(DEMO_TEXT)
        source = Source(
            notebook_id=notebook.id,
            type="markdown",
            title="Introduction to ML.md",
            parsed_text=DEMO_TEXT,
            word_count=count_words(DEMO_TEXT),
            token_count=count_tokens(DEMO_TEXT),
            status="ready",
            metadata_json={"seeded": True},
        )
        db.add(source)
        db.flush()

        for c in chunks_data:
            db.add(
                Chunk(
                    source_id=source.id,
                    notebook_id=notebook.id,
                    chunk_index=c.chunk_index,
                    text=c.text,
                    token_count=c.token_count,
                    start_offset=c.start_offset,
                    end_offset=c.end_offset,
                )
            )

        db.commit()
        print(f"Seeded demo notebook for {DEV_USER_EMAIL}")
        print(f"Notebook ID: {notebook.id}")


if __name__ == "__main__":
    seed()
