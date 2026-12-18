# Contributing to ElastAlert3

Open pull requests against master. Include regression tests, describe compatibility
and migration steps, and update both READMEs and changelogs when behavior changes.
Preserve copyright notices and attribution.

Run from the repository root in a clean Python 3.14 environment.

```bash
python -m pip install -r requirements-dev.txt .
TZ=UTC PYTHONPATH=tests python -m pytest -q tests
docker build -t elastalert3:test .
docker run --rm --network none --entrypoint elastalert-queue elastalert3:test --help
```

CI runs on master, pull requests, manual runs and published releases.
Some provider tests require network access with dummy credentials.
For a stable release, match setup.py to the version, finalize both changelogs,
then publish a GitHub release with a tag such as v1.3 on the tested commit.
After both checks pass, CI publishes ghcr.io/ildarmf/elastalert3:1.3.
Check package visibility before advertising anonymous pulls. No PyPI upload runs.

## Участие в разработке

Открывайте PR в master. Добавьте тесты и опишите совместимость и порядок
обновления. При изменении поведения обновите README и журнал на обоих языках.
Команды проверки приведены выше. Часть тестов обращается к внешним API
с фиктивными данными.

Для выпуска согласуйте версию в setup.py с тегом, обновите оба журнала
и опубликуйте стабильный GitHub Release с тегом вида v1.3. После проверок
CI загрузит образ с версией без префикса v в GHCR. Перед анонсом проверьте
видимость пакета. Публикация в PyPI отключена.
