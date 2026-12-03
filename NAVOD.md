# Automatické recenze z Heureky na CoolCase.cz

Každý den ráno GitHub sám stáhne recenze z Heureky, aktualizuje widget a zveřejní ho na stálé adrese.
E-shop si ho odtud načítá, takže už nic nenahráváš. Je to zdarma a nemusí ti běžet počítač.

## Nastavení (jednou, cca 10 minut)

1. **Založ si účet** na github.com (pokud ho nemáš).
2. **Vytvoř nový repozitář**: tlačítko New, název `recenze`, typ **Public** (GitHub Pages zdarma vyžadují veřejný repozitář; klíč tam vidět nebude, je v trezoru, viz bod 4). Zaškrtni "Add a README".
3. **Nahraj soubory** z této složky: v repozitáři Add file → Upload files a přetáhni celý obsah složky `heureka-recenze`, včetně složky `.github`.
   Tip: Windows složky začínající tečkou někdy skrývá. Když se `.github` nenahraje, vytvoř soubor ručně přes Add file → Create new file, jako název napiš `.github/workflows/recenze.yml` a vlož obsah souboru `recenze.yml`.
4. **Ulož klíč**: Settings → Secrets and variables → Actions → New repository secret
   - Name: `HEUREKA_REVIEW_URL`
   - Secret: celá adresa exportu i s klíčem
5. **Zapni Pages**: Settings → Pages → Source: **GitHub Actions**.
6. **Spusť poprvé ručně**: záložka Actions → Recenze z Heureky → Run workflow. Do minuty by měl svítit zeleně.
7. Widget pak najdeš na adrese:
   `https://TVOJE-JMENO.github.io/recenze/recenze-mobiwear.js`
   Náhled je na `https://TVOJE-JMENO.github.io/recenze/nahled.html`.
8. **Do šablony detailu produktu v Eshop-rychle** vlož (jednou, napořád):
   ```html
   <div id="cc-recenze"></div>
   <script src="https://TVOJE-JMENO.github.io/recenze/recenze-mobiwear.js" defer></script>
   ```

Hotovo. Od té doby se každý den samo stáhne nové a e-shop to hned zobrazí.

## Dobré vědět
- `archiv-recenzi.json` v repozitáři si skript sám udržuje (Heureka v exportu drží jen poslední recenze). Nemaž ho.
- Když se běh nepovede (třeba Heureka nebude dostupná), GitHub ti pošle e-mail. Widget mezitím ukazuje poslední funkční verzi.
- Čas běhu změníš v `.github/workflows/recenze.yml` na řádku `cron`.
- Všechny značky místo jen Mobiwear: v `recenze.yml` změň `--brand "Mobiwear"` na `--brand ""` a v šabloně odkaz na `recenze-vse.js`.
