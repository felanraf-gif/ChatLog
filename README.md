# ChatLog

Lokalne archiwum rozmów z ChatGPT dla Ubuntu. Projekt jest niezależny od Towarzysza V9; integracja może powstać później jako osobny, kontrolowany interfejs odczytu.

## Zakres

- rozszerzenie Chrome przekazuje rozmowy wyłącznie do lokalnego odbiornika;
- odbiornik Python zapisuje archiwum Markdown i JSON;
- SQLite FTS5 zapewnia wyszukiwanie pełnotekstowe;
- kopie zapasowe obejmują spójny snapshot bazy SQLite oraz pliki archiwum JSON/Markdown.

Wymagany jest Python 3.10+ z SQLite FTS5 oraz Chrome. Podstawowe funkcje nie wymagają zewnętrznych pakietów Python. Opcjonalna synchronizacja Google Drive wymaga zależności z `requirements-drive.txt`. Dane trafiają domyślnie do `~/.local/share/chatlog`.

## Uruchomienie

1. Wygeneruj token w terminalu: `python3 -c 'import secrets; print(secrets.token_urlsafe(32))'`.
2. W terminalu projektu uruchom `PYTHONPATH=src python3 -m chatlog.cli init`.
3. Uruchom odbiornik: `PYTHONPATH=src python3 -m chatlog.cli serve`. Wklej token po pojawieniu się pytania. Odbiornik działa tylko na `127.0.0.1:8765`.
4. W Chrome otwórz `chrome://extensions`, włącz tryb deweloperski i wybierz **Załaduj rozpakowane** wskazując folder `extension/` tego projektu.
5. W ustawieniach rozszerzenia wklej ten sam token. Automatyczny zapis jest domyślnie włączony; można go wyłączyć. Na stronie rozmowy jest też przycisk **Zapisz w ChatLog**. Rozszerzenie odczytuje widoczną treść rozmowy na `chatgpt.com` i wysyła ją wyłącznie do lokalnego odbiornika.

Polecenia poniżej można uruchamiać z dowolnego katalogu, zastępując `src` pełną ścieżką `/home/rafal-mos/Projects/chatlog/src`:

```sh
PYTHONPATH=src python3 -m chatlog.cli search "szukana fraza"
PYTHONPATH=src python3 -m chatlog.cli backup "$HOME/chatlog-backup.zip"
```

Backup tworzy spójny obraz SQLite i dołącza pliki Markdown/JSON. Nie usuwa ani nie nadpisuje archiwum źródłowego.

## Granice MVP

Zapis przechwytuje tekst widoczny w strukturze DOM ChatGPT; nie zapisuje załączników ani plików audio/wideo. Zmiana interfejsu ChatGPT może wymagać aktualizacji selektora wiadomości. Import wcześniejszego eksportu ChatGPT, odtwarzanie backupu i integracja z Towarzyszem V9 pozostają osobnymi zadaniami.

## Układ

- `docs/plan.md` — architektura, kolejność prac, testy i ryzyka.
- `extension/` — rozszerzenie Chrome Manifest V3.
- `src/chatlog/` — odbiornik i narzędzia CLI.



## Eksport do NotebookLM

Każdy zapis lub aktualizacja rozmowy automatycznie odświeża jej źródło Markdown w:
~/.local/share/chatlog/exports/notebooklm/inbox/RRRR/MM/.

Eksport jest deterministycznym materiałem źródłowym: zachowuje kolejność wiadomości, metadane i instrukcje analizy dla NotebookLM. Nie generuje samodzielnie streszczeń ani nie wysyła danych do Google.

Aby odbudować eksporty dla całego istniejącego archiwum:
PYTHONPATH=src python3 -m chatlog.cli export

NotebookLM może korzystać z tych plików po dodaniu ich jako źródeł. Automatyczne dodawanie źródeł do prywatnego NotebookLM pozostaje osobnym etapem integracji; nie zakładamy dostępności stabilnego, oficjalnego API do tego procesu.

Aby zbudować jeden zbiorczy plik źródłowy dla NotebookLM:
`PYTHONPATH=src python3 -m chatlog.cli bundle`
Wynik: `~/.local/share/chatlog/exports/notebooklm/drive/ChatLog - Baza wiedzy.md`.

## Google Drive (opcjonalna synchronizacja)

Wymagania: `requirements-drive.txt` oraz OAuth 2.0 client typu Desktop app zapisany jako `~/.config/chatlog/google-drive-client.json`.
- `PYTHONPATH=src python3 -m chatlog.cli drive-auth` — autoryzacja konta Google.
- `PYTHONPATH=src python3 -m chatlog.cli drive-sync` — utworzenie lub aktualizacja jednego pliku Markdown w folderze Drive `ChatLog`.
Aplikacja używa ograniczonego zakresu `drive.file`; token i konfiguracja synchronizacji są przechowywane lokalnie w `~/.config/chatlog` z prawami 0600. Nie dodano jeszcze harmonogramu; najpierw należy sprawdzić import źródła w NotebookLM.


## Bezpieczeństwo i prywatność

- Odbiornik nasłuchuje wyłącznie na `127.0.0.1`; żądania POST wymagają tokenu i sprawdzenia nagłówków Host/Origin.
- Token odbiornika jest przechowywany w `chrome.storage.local`. Opcjonalna konfiguracja OAuth i token Google Drive są przechowywane lokalnie w `~/.config/chatlog` z prawami katalogu `0700` i plików `0600`.
- Zakres Google Drive to `drive.file`; synchronizacja nie uruchamia się automatycznie.
- Nie umieszczaj w repozytorium prawdziwych tokenów, plików OAuth, archiwów rozmów, baz danych ani kopii zapasowych.
- Rozmowy mogą zawierać dane osobowe i poufne informacje. Chroń lokalny katalog danych i kopie zapasowe.

## Struktura projektu

- `extension/` — rozszerzenie Chrome Manifest V3.
- `src/chatlog/` — lokalny odbiornik, CLI, eksport i opcjonalna synchronizacja.
- `scripts/` — pomocnicze skrypty uruchomieniowe.
- `docs/` — plan, architektura i ryzyka.
- `requirements-drive.txt` — zależności wyłącznie dla opcjonalnej integracji Google Drive.

## Weryfikacja

Kontrola składni modułów Python:

```sh
python3 -m compileall -q src/chatlog scripts
```

Pomoc CLI:

```sh
PYTHONPATH=src python3 -m chatlog.cli --help
```

Testy automatyczne (bez dodatkowych zależności):

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
```
