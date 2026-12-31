# Client Windows di OpenCare

Programma desktop per Windows che apre OpenCare in una finestra nativa, senza
browser. Usa Microsoft Edge WebView2, già presente su Windows 10 e 11 aggiornati
(in alternativa si installa il *Microsoft Edge WebView2 Runtime* dal sito
Microsoft).

## Compilare l'eseguibile

Requisiti: Windows 10/11, Python 3.12 installato da python.org.

Fare doppio clic su `build.bat`. Lo script crea l'ambiente `.venv-build`,
installa `pywebview` e `pyinstaller`, e produce:

```
windows-client\dist\OpenCareClient.exe
```

L'eseguibile è un file unico, non serve Python sulla macchina che lo usa.
Copia `OpenCareClient.exe` dove vuoi (per esempio sul Desktop).

Il file `build\OpenCareClient\OpenCareClient.pkg` è solo un passaggio interno
di PyInstaller: non è l'eseguibile e si può ignorare.

## Usare il client

Prima di aprire il client attiva il tunnel **WireGuard** (app WireGuard per
Windows): senza VPN il server non risponde.

1. Doppio clic su `OpenCareClient.exe`.
2. Al primo avvio chiede l'indirizzo del server, per esempio
   `https://opencare.example.org` (va bene anche `http://192.168.0.109:5173`
   in rete locale). Il valore viene ricordato in
   `%APPDATA%\OpenCare\client.json`.
3. Si apre la finestra di OpenCare: si accede con utente, password e codice
   struttura come dal browser.

In basso a destra della finestra c'è il tasto **Ricarica** (funziona anche
con F5 o Ctrl+R): se il client mostra il messaggio "serve la VPN" o un errore,
attiva WireGuard e premi **Ricarica**.

Da riga di comando:

```
OpenCareClient.exe --url https://opencare.example.org   imposta l'indirizzo e apre
OpenCareClient.exe --setup                              chiede un nuovo indirizzo
OpenCareClient.exe --selftest                           verifica i componenti ed esce
```

## Limiti noti

- Il client è un contenitore della stessa interfaccia web: funzioni e dati sono
  quelli del server a cui si collega.
- La sessione con cookie `Secure` richiede HTTPS: con `http://` il login
  funziona ma la sessione non sopravvive alla chiusura della finestra.
- Il file `OpenCareClient.exe` non è versionato (pesa decine di MB): si
  ricompila con `build.bat` da questo repository.
