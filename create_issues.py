#!/usr/bin/env python3
import argparse
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path


DETAILS = Path("details.toml")


def github_repository():
    try:
        origin = subprocess.check_output(
            ["git", "remote", "get-url", "origin"],
            encoding="utf-8",
        ).strip()
    except FileNotFoundError:
        sys.exit("Установите Git или укажите репозиторий через --repo OWNER/REPO.")
    except subprocess.CalledProcessError:
        sys.exit("Не удалось прочитать origin из текущего каталога. Укажите --repo OWNER/REPO.")

    match = re.fullmatch(
        r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
        r"([A-Za-z0-9-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?",
        origin,
        flags=re.IGNORECASE,
    )
    if match is None:
        sys.exit("Укажите в origin URL репозитория github.com по HTTPS или SSH либо передайте --repo OWNER/REPO.")
    return match.group(1)


def main():
    parser = argparse.ArgumentParser(description="Создать GitHub Issues по вопросам из details.toml.")
    parser.add_argument(
        "--repo",
        metavar="OWNER/REPO",
        help="репозиторий на GitHub, по умолчанию origin из текущего каталога",
    )
    parser.add_argument("--apply", action="store_true", help="создать issues; по умолчанию вывести предпросмотр")
    args = parser.parse_args()
    if args.repo is not None and not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", args.repo):
        parser.error("--repo должен иметь формат OWNER/REPO")
    repo = args.repo if args.repo is not None else github_repository()

    with DETAILS.open("rb") as file:
        questions = tomllib.load(file)["sections"]["sections"]
    if not isinstance(questions, list) or not questions or any(
        not isinstance(question, str) or not question.strip() for question in questions
    ):
        parser.error("В details.toml ожидается непустой список формулировок вопросов")

    print(f"Репозиторий — {repo}", flush=True)
    if args.apply:
        if shutil.which("gh") is None:
            parser.exit(1, "Установите GitHub CLI (gh) и выполните gh auth login.\n")
        existing_titles = set(subprocess.check_output(
            [
                "gh", "api", "--hostname", "github.com", "--paginate",
                f"repos/{repo}/issues?state=all&per_page=100",
                "--jq", ".[] | select(has(\"pull_request\") | not) | .title",
            ],
            encoding="utf-8",
        ).splitlines())

    for number, question in enumerate(questions, start=1):
        title = f"Вопрос {number}"
        if not args.apply:
            print(f"{title} — {question}")
        elif title in existing_titles:
            print(f"{title} — уже есть", flush=True)
        else:
            print(f"{title} — {question}", flush=True)
            subprocess.run(
                [
                    "gh", "issue", "create", "--repo", f"github.com/{repo}",
                    "--title", title, "--body-file", "-",
                ],
                input=question + "\n",
                encoding="utf-8",
                check=True,
            )


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError:
        sys.exit("Команда gh завершилась с ошибкой. После её устранения можно повторить запуск.")
    except (OSError, KeyError, tomllib.TOMLDecodeError) as error:
        sys.exit(f"Ошибка при подготовке issues: {error}")
