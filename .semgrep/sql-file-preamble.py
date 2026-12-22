from Formatter.ArticleFormatter import ArticleFormatter
from main import write_sql_file

_SQL_PREAMBLE = "SET sql_mode = CONCAT(@@sql_mode, ',NO_AUTO_VALUE_ON_ZERO');"


def bad(path, articles):
    with path.open("w", encoding="utf-8") as file:
        for command in ArticleFormatter(articles).iter_format("articles"):
            # ruleid: etl-sql-file-without-preamble
            file.write(command)


def bad_lines(path, articles):
    commands = ArticleFormatter(articles).iter_format("articles")
    with path.open("w", encoding="utf-8") as file:
        # ruleid: etl-sql-file-without-preamble
        file.writelines(commands)


def bad_literal(path):
    # ruleid: etl-sql-file-without-preamble
    path.write_text("INSERT INTO polls (id) VALUES (0);", encoding="utf-8")


def bad_fstring(file, table, row_id):
    # ruleid: etl-sql-file-without-preamble
    file.write(f"INSERT INTO {table} (id) VALUES ({row_id});\n")


def good(path, articles):
    # ok: etl-sql-file-without-preamble
    write_sql_file(path, ArticleFormatter(articles).iter_format("articles"))


def good_other_file(path, summary):
    # ok: etl-sql-file-without-preamble
    path.write_text(summary, encoding="utf-8")


class WithoutPreamble:
    # ruleid: etl-write-sql-file-drops-preamble
    def write_sql_file(path, commands):
        with path.open("w", encoding="utf-8") as file:
            for command in commands:
                file.write(command)


class WithPreamble:
    # ok: etl-write-sql-file-drops-preamble
    def write_sql_file(path, commands):
        with path.open("w", encoding="utf-8") as file:
            file.write(_SQL_PREAMBLE)
            for command in commands:
                file.write(command)
