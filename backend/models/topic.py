from sqlalchemy import Column, Integer, String, ForeignKey, Text
from sqlalchemy.orm import relationship
from database import Base

class Topic(Base):
    __tablename__ = "topics"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    topic_name = Column(String, index=True, nullable=False)

    # Comma-separated topic names this topic connects to / is connected from
    connected_to = Column(Text, nullable=True)
    connected_from = Column(Text, nullable=True)

    document = relationship("Document", back_populates="topics")
