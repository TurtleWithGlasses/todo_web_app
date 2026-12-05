from sqlalchemy import Column, Integer, String
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()

class Task(Base):
    __tablename__ = "tasks"
    position = Column(Integer, nullable=False, default=0)
    id = Column(Integer, primary_key=True)
    text = Column(String, nullable=False)
    data_status = Column(String, default="☐")
    work_status = Column(String, default="☐")
    month = Column(String, nullable=False, default="")  # e.g. "2026-05"
    # Optional, from the same category list as the daily page. One per
    # task: set for every month of a task at once (see set_month_task_category).
    category = Column(String, nullable=True, default="")


class Setting(Base):
    __tablename__ = "settings"
    key = Column(String, primary_key=True)
    value = Column(String, default="")


class TaskLink(Base):
    """Entity-level metadata for a task, keyed by its normalized title.

    Tasks themselves are derived from the title on every read, so this
    table only exists to hold what cannot be derived - currently the
    "is a revision of" relationship. Rows are sparse: a task without
    lineage has no row here at all.
    """
    __tablename__ = "task_links"
    id = Column(Integer, primary_key=True)
    norm_title = Column(String, nullable=False, unique=True, index=True)
    parent_norm_title = Column(String, nullable=True, index=True)


class Category(Base):
    __tablename__ = "categories"
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False, unique=True)
    color = Column(String, nullable=False, default="#06b6d4")
    position = Column(Integer, nullable=False, default=0)


class DailyTask(Base):
    __tablename__ = "daily_tasks"
    id = Column(Integer, primary_key=True)
    title = Column(String, nullable=False)
    description = Column(String, default="")
    time = Column(String, default="")          # e.g. "14:00"
    category = Column(String, default="")      # Yazılım | Veri Analizi | Kişisel | Toplantılar
    priority = Column(String, default="orta")  # acil | orta | düşük
    status = Column(String, default="yapılacak")  # yapılacak | yapılıyor | tamamlandı
    date = Column(String, nullable=False)      # ISO date string e.g. "2026-03-10"
    position = Column(Integer, nullable=False, default=0)
    repeat_group_id = Column(Integer, nullable=True)  # NULL = standalone, N = repeat group
    email_link = Column(String, nullable=True, default="")  # optional Outlook web link