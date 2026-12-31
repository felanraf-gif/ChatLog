# Rozszerzenie ChatLog

Rozszerzenie Manifest V3 zapisuje tekst bieżącej rozmowy do lokalnego odbiornika. Po załadowaniu strony i po nowych wiadomościach wykonuje zapis automatyczny (można go wyłączyć w opcjach); przycisk na stronie pozwala zapisać ręcznie.

Wysyłka do odbiornika przechodzi przez service worker rozszerzenia. Content script nie otrzymuje tokenu.
