# Plan projektu ChatLog

## Architektura

Rozszerzenie Chrome obserwuje widoczną treść rozmowy i przesyła ją do odbiornika Python nasłuchującego wyłącznie na `127.0.0.1`. Odbiornik wymaga tokenu, waliduje żądania, zapisuje Markdown i JSON oraz indeksuje treść i metadane w SQLite FTS5. Wyszukiwanie i backup są dostępne lokalnie. Późniejsza integracja z Towarzyszem V9 ma być oddzielnym, kontrolowanym interfejsem odczytu.

## Etapy i weryfikacja

1. Ustalić format rozmowy, nazewnictwo i zakres danych. Sprawdzić normalizację i stabilne identyfikatory.
2. Zbudować odbiornik lokalny. Sprawdzić poprawny zapis, ponowne przesłanie, niepoprawne dane i odrzucanie żądań spoza dozwolonego źródła.
3. Dodać Markdown, JSON, SQLite i FTS5. Sprawdzić zgodność eksportów, wyszukiwanie i aktualizację indeksu.
4. Dodać rozszerzenie. Sprawdzić nowe wiadomości, odświeżenie strony, duplikaty oraz zmianę interfejsu ChatGPT.
5. Dodać backup i odtwarzanie. Sprawdzić kompletność oraz integralność danych.
6. Osobno rozważyć autostart po zalogowaniu i integrację z V9.

## Ryzyka

- Zmiany interfejsu ChatGPT mogą przerwać przechwytywanie; rozszerzenie powinno sygnalizować nieobsługiwany układ.
- Lokalny odbiornik musi sprawdzać źródło żądania i chronić się przed żądaniami inicjowanymi przez obce strony.
- Rozmowy mogą zawierać dane wrażliwe; lokalizacja archiwum i kopii zapasowych wymaga ochrony.
- Automatyczne przechwytywanie nie obejmie wcześniejszych rozmów; ich import wymaga osobnego etapu.

## Ograniczenia zakresu

Nie przechowujemy haseł ani tokenów sesji. Dane z rozszerzenia mają trafiać wyłącznie do lokalnego odbiornika. Projekt nie wymaga zewnętrznych zależności. Rozszerzenie trzeba ręcznie załadować jako rozpakowane w Chrome; nie zmienia konfiguracji Chrome ani ustawień systemowych automatycznie.

## Eksport wiedzy do NotebookLM — etap 1

Status: wdrożony lokalny eksport źródeł Markdown.

- Każdy zapis lub aktualizacja rozmowy odświeża odpowiadający jej plik w `exports/notebooklm/inbox/RRRR/MM/`.
- Polecenie `chatlog export` odbudowuje eksporty dla całego istniejącego archiwum.
- Eksport zachowuje metadane, kolejność i treść wiadomości; nie udaje streszczenia AI.
- Pliki są zapisywane atomowo i ponowne wykonanie eksportu aktualizuje ten sam plik.
- Awaria eksportu nie blokuje zapisu oryginalnej rozmowy.
- Eksporty są pochodne od archiwum JSON i można je odtworzyć; nie zmieniają źródłowych rozmów.

## Integracja z NotebookLM — etap 2

Do wykonania po zatwierdzeniu zakresu synchronizacji danych z Google:

1. Wybrać sposób synchronizacji lokalnego eksportu z Google Drive.
2. Przetestować import jednego źródła z Drive do prywatnego NotebookLM i automatyczne odświeżanie.
3. Ustalić strategię źródeł zbiorczych, aby nie zużywać limitu źródeł osobnym plikiem dla każdej rozmowy.
4. Dopiero po teście dodać automatyczne przekazywanie kolejnych aktualizacji.

Granice:
- Brak wysyłania rozmów do Google bez świadomej zgody użytkownika na synchronizację.
- Brak automatycznego klikania w NotebookLM jako docelowej, kruchej integracji.
- Brak zakładania istnienia publicznego API NotebookLM do dodawania źródeł.
- Notion pozostaje rejestrem decyzji i postępu, a NotebookLM bazą wiedzy źródłowej.

## Zbiorcze źródło NotebookLM

Dodano generator jednego pliku `exports/notebooklm/drive/ChatLog - Baza wiedzy.md`.
Generator agreguje wszystkie archiwalne rozmowy JSON, zachowuje pełny przebieg i sortuje sesje chronologicznie. Ma bezpieczny próg 450 tys. słów / 180 MB, poniżej limitów źródła NotebookLM. Polecenie: `PYTHONPATH=src python3 -m chatlog.cli bundle`.

## Google Drive synchronizacja — implementacja przygotowana, OAuth oczekuje

- Dodano `drive_sync.py`: OAuth scope `drive.file` (tylko pliki utworzone/otwarte przez ChatLog), lokalne tokeny i stan synchronizacji z uprawnieniami 0600.
- Dodano polecenia `drive-auth` i `drive-sync`.
- Synchronizacja tworzy folder `ChatLog` i jeden plik Markdown `ChatLog - Baza wiedzy.md`; kolejne uruchomienia aktualizują ten sam plik i pomijają upload, gdy SHA-256 się nie zmienił.
- Wymagany plik OAuth typu Desktop app w `~/.config/chatlog/google-drive-client.json`.
- Brak automatycznego uploadu przed zakończeniem OAuth i testem NotebookLM.
