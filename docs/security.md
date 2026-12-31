# Model bezpieczeństwa i prywatności ChatLog

## Granice zaufania

1. Rozszerzenie działa na stronach `https://chatgpt.com/*`.
2. Rozszerzenie przekazuje dane do odbiornika na `127.0.0.1:8765`.
3. Odbiornik waliduje strukturę danych i token, po czym zapisuje treść lokalnie.
4. Google Drive jest oddzielną, opcjonalną granicą zewnętrzną. Synchronizacja wymaga osobnego OAuth i jawnego polecenia `drive-sync`.

## Zabezpieczenia obecne w kodzie

- Odbiornik jest związany z adresem loopback, a nie interfejsem sieciowym.
- Żądania POST wymagają tokenu `X-ChatLog-Token`.
- Odbiornik sprawdza nagłówki Host i Origin.
- Rozszerzenie ma ograniczone `matches` do `chatgpt.com` i host permission do lokalnego endpointu.
- Token odbiornika jest przechowywany w `chrome.storage.local`. Opcjonalne pliki OAuth i token synchronizacji są przechowywane poza repozytorium, w katalogu użytkownika z uprawnieniami `0700`/`0600`.
- Zakres Google Drive ograniczono do `drive.file`.

## Dane, których nie wolno publikować

- archiwum rozmów JSON/Markdown i eksporty NotebookLM;
- pliki SQLite, backupy i dane użytkownika;
- token odbiornika, tokeny Google i pliki klienta OAuth;
- prywatne logi i konfiguracje lokalne.

`.gitignore` wyklucza typowe pliki tokenów, OAuth, bazy danych, archiwa i lokalne środowiska. Przed każdym publicznym wydaniem należy dodatkowo sprawdzić zawartość indeksu Git.

## Ograniczenia

- Token jest wspólnym sekretem między rozszerzeniem a odbiornikiem; jego ujawnienie umożliwia zapis do lokalnego endpointu.
- Ochrona loopback/Host/Origin ogranicza ryzyko, ale nie jest pełnym sandboxem przeglądarki.
- Treść rozmów może być poufna. Lokalny zapis nie oznacza automatycznie szyfrowania danych na dysku.
- Synchronizacja Google Drive wysyła zbiorczy plik Markdown poza urządzenie; uruchamiać ją tylko po świadomej decyzji.
- Zmiany DOM ChatGPT mogą wpłynąć na zakres przechwytywania.

## Przed publikacją

1. Przejrzeć `git status` i `git diff --cached`.
2. Wykonać skan sekretów.
3. Potwierdzić, że nie dodano katalogu danych użytkownika, OAuth, tokenów ani backupów.
4. Uruchomić kontrolę składni i test dymny na danych tymczasowych.
