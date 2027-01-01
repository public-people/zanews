from django.contrib.postgres.indexes import GinIndex
from django.db import migrations


index = GinIndex(
    fields=["published_at", "full_text_search"],
    name="articles_pubdate_fts_gin",
)


class Migration(migrations.Migration):
    dependencies = [
        ("articles", "0011_auto_20200205_2010"),
    ]

    operations = [
        migrations.RunSQL(
            sql="CREATE EXTENSION IF NOT EXISTS btree_gin",
            reverse_sql=migrations.RunSQL.noop,
        ),
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL(
                    sql=(
                        'CREATE INDEX IF NOT EXISTS "articles_pubdate_fts_gin" '
                        'ON "articles_article" USING GIN '
                        '("published_at", "full_text_search")'
                    ),
                    reverse_sql=(
                        'DROP INDEX IF EXISTS "articles_pubdate_fts_gin"'
                    ),
                ),
            ],
            state_operations=[
                migrations.AddIndex(model_name="article", index=index),
            ],
        ),
    ]
