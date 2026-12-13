"""Czech translations of the user interface, keyed by the English text.

Placeholders in braces ({name}, {count}, ...) must stay the same as in the
English text. tests/test_i18n.py checks that every text is translated.
"""

CS_TEXTS = {
    # --- core: progress and plan messages
    "Comparing {name}": "Porovnávám {name}",
    "Kept (best photo of the series).": "Ponechána (nejlepší fotka série).",
    "Kept (original).": "Ponechán (originál).",
    "Already has the correct name in the correct folder.": "Už má správný název ve správné složce.",
    "Duplicate target path in plan: {path}": "Dva soubory by dostaly stejný cíl: {path}",
    "Target file already exists: {path}": "Cílový soubor už existuje: {path}",
    "Skipped: {name}": "Přeskočeno: {name}",
    "Moved and renamed: {name}": "Přesunuto a přejmenováno: {name}",
    "Renamed: {old} -> {new}": "Přejmenováno: {old} -> {new}",
    "Moved: {name}": "Přesunuto: {name}",
    "Copied: {name}": "Zkopírováno: {name}",
    "Copied and renamed: {name}": "Zkopírováno a přejmenováno: {name}",
    "Reading {name}": "Načítám {name}",
    "Analyzing {name}": "Analyzuji {name}",

    # --- language switch
    "Please wait": "Počkejte prosím",
    "The language can be changed after the operation ends.":
        "Jazyk lze změnit až po dokončení operace.",
    "Language:": "Jazyk:",

    # --- execution errors
    "The operation could not continue because a temporary working file already exists "
    "in the selected folder.\n\nTry removing old temporary files and run the operation again.":
        "Operace nemohla pokračovat, protože ve vybrané složce už existuje dočasný pracovní "
        "soubor.\n\nOdstraňte staré dočasné soubory a spusťte operaci znovu.",
    "The operation could not continue because the application does not have permission "
    "to access one or more files.\n\nClose any programs that may be using the files and try again.":
        "Operace nemohla pokračovat, protože aplikace nemá přístup k jednomu nebo více "
        "souborům.\n\nZavřete programy, které mohou soubory používat, a zkuste to znovu.",
    "The operation could not continue because one or more files were not found.\n\n"
    "The selected folder may have changed since preview was created. "
    "Please go back, create a new preview, and try again.":
        "Operace nemohla pokračovat, protože jeden nebo více souborů nebylo nalezeno.\n\n"
        "Obsah složky se mohl od vytvoření náhledu změnit. "
        "Vraťte se zpět, vytvořte nový náhled a zkuste to znovu.",
    "The operation could not be completed.\n\nPlease review the selected folder and try "
    "again.\n\nTechnical details:\n{details}":
        "Operaci se nepodařilo dokončit.\n\nZkontrolujte vybranou složku a zkuste to "
        "znovu.\n\nTechnické podrobnosti:\n{details}",
    "No files were changed.\n\nFiles in the folder changed after the preview was created. "
    "Please go back and create a new preview.\n\nDetails:\n{details}":
        "Žádný soubor nebyl změněn.\n\nSoubory ve složce se po vytvoření náhledu změnily. "
        "Vraťte se zpět a vytvořte nový náhled.\n\nPodrobnosti:\n{details}",
    "The operation failed and some files could not be returned to their original place "
    "automatically.\n\nPlease check the files listed below.\n\n{details}\n\n"
    "The list of planned changes is saved in the log:\n{log}":
        "Operace selhala a některé soubory se nepodařilo automaticky vrátit na původní "
        "místo.\n\nZkontrolujte prosím soubory uvedené níže.\n\n{details}\n\n"
        "Seznam plánovaných změn je uložen v protokolu:\n{log}",
    "A file is probably open in another program. Close it and try again.":
        "Soubor je pravděpodobně otevřený v jiném programu. Zavřete ho a zkuste to znovu.",
    "The operation failed, but all files were returned to their original state. "
    "Nothing was changed.\n\n{hint}Technical details:\n{details}":
        "Operace selhala, ale všechny soubory byly vráceny do původního stavu. "
        "Nic se nezměnilo.\n\n{hint}Technické podrobnosti:\n{details}",

    # --- preview page
    "Preview operations": "Náhled operací",
    "This page shows all planned file operations before execution.":
        "Tato stránka ukazuje všechny plánované operace se soubory před jejich provedením.",
    "Review planned operations before execution.":
        "Před provedením zkontrolujte plánované operace.",
    "Preview of all planned operations. Status OK means the file will be processed. "
    "Status SKIP means no change is needed.":
        "Náhled všech plánovaných operací. Stav OK znamená, že soubor bude zpracován. "
        "Stav PŘESKOČIT znamená, že není potřeba žádná změna.",
    "No preview loaded.": "Náhled není načten.",
    "No conflicts.": "Žádné konflikty.",
    "Execution progress": "Průběh provádění",
    "Shows progress while files are being processed.":
        "Ukazuje průběh během zpracování souborů.",
    "Time correction...": "Oprava času...",
    "Shift the time of photos from a camera that had a wrongly set clock.":
        "Posune čas fotek z fotoaparátu, který měl špatně nastavené hodiny.",
    "Back": "Zpět",
    "Return to the setup page without changing any files.":
        "Vrátí se na úvodní stránku bez jakékoli změny souborů.",
    "Execute": "Provést",
    "Run the planned operations shown in this preview.":
        "Provede plánované operace zobrazené v tomto náhledu.",
    "Preparing file operations...": "Připravuji operace se soubory...",
    "Execution completed successfully.": "Provádění bylo úspěšně dokončeno.",
    "Execution completed": "Hotovo",
    "Execution failed. Go back and create a new preview.":
        "Provádění selhalo. Vraťte se zpět a vytvořte nový náhled.",
    "Execution failed": "Provádění selhalo",
    "Confirm execution": "Potvrzení",
    "Planned operations": "Plánované operace",
    "Each row shows one planned rename, move, or copy operation.":
        "Každý řádek je jedno plánované přejmenování, přesun nebo kopírování.",
    "Old name": "Původní název",
    "New name": "Nový název",
    "Date": "Datum",
    "Date source": "Zdroj data",
    "Target folder": "Cílová složka",
    "Status": "Stav",
    "Preview summary": "Souhrn náhledu",
    "Summary of detected files, planned operations, skipped files, and errors.":
        "Souhrn nalezených souborů, plánovaných operací, přeskočených souborů a chyb.",
    "Conflicts": "Konflikty",
    "If conflicts are listed here, execution will be blocked until they are resolved.":
        "Pokud jsou zde uvedeny konflikty, provedení je zablokováno, dokud se nevyřeší.",
    "SKIP": "PŘESKOČIT",
    "Files found: {files} | EXIF dates: {exif} | Video dates: {video} | Name dates: {name} | "
    "File dates: {file} | Planned operations: {planned} | Skipped: {skipped} | "
    "Ignored files: {ignored} | Conflicts: {conflicts} | Errors: {errors}":
        "Nalezeno souborů: {files} | Datum z EXIF: {exif} | Datum z videa: {video} | "
        "Datum z názvu: {name} | Datum souboru: {file} | Plánovaných operací: {planned} | "
        "Přeskočeno: {skipped} | Ignorováno: {ignored} | Konflikty: {conflicts} | "
        "Chyby: {errors}",
    "Operation completed successfully.\n\nProcessed files: {total}\nChanged files: {changed}\n"
    "Skipped files: {skipped}":
        "Operace byla úspěšně dokončena.\n\nZpracováno souborů: {total}\n"
        "Změněno souborů: {changed}\nPřeskočeno souborů: {skipped}",
    "Missing preview": "Chybí náhled",
    "No preview data is loaded.": "Není načten žádný náhled.",
    "Execution blocked": "Provedení zablokováno",
    "Conflicts were detected. Execution is blocked until conflicts are resolved.":
        "Byly nalezeny konflikty. Provedení je zablokováno, dokud se nevyřeší.",
    "Preview error": "Chyba náhledu",
    "Do you want to execute these operations?\n\nProcessed files: {total}\n"
    "Files with changes: {changed}\nSkipped files: {skipped}":
        "Chcete provést tyto operace?\n\nZpracovaných souborů: {total}\n"
        "Souborů se změnou: {changed}\nPřeskočených souborů: {skipped}",
    "Corrected time. Original time: {date}": "Opravený čas. Původní čas: {date}",
    "Time-corrected: {count}": "S opraveným časem: {count}",
    "An error occurred during preview:\n\n{error}": "Při vytváření náhledu došlo k chybě:\n\n{error}",
    "Date taken, read from the photo's EXIF metadata.":
        "Datum pořízení, přečtené z EXIF metadat fotky.",
    "Recording date, read from the video's metadata.":
        "Datum natočení, přečtené z metadat videa.",
    "Date read from the file name (e.g. WhatsApp, screenshots).":
        "Datum přečtené z názvu souboru (např. WhatsApp, snímky obrazovky).",
    "File modification date. It may be the date the file was copied or downloaded, "
    "not the date it was taken.":
        "Datum změny souboru. Může jít o datum zkopírování nebo stažení, "
        "ne o datum pořízení.",

    # --- series / duplicates page
    "✔ Keep": "✔ Ponechat",
    "✖ Move away": "✖ Přesunout",
    "Open photo": "Otevřít fotku",
    "Open folder": "Otevřít složku",
    "(selected folder)": "(vybraná složka)",
    "Confirm": "Potvrzení",
    "Moving files...": "Přesouvám soubory...",
    "Done": "Hotovo",
    "Execution failed. Go back and run the analysis again.":
        "Provádění selhalo. Vraťte se zpět a spusťte hledání znovu.",
    "Click to switch between Keep and Move.\nRight-click to open the photo.":
        "Kliknutím přepnete mezi Ponechat a Přesunout.\nPravým tlačítkem fotku otevřete.",
    "Duplicates": "Duplicity",
    "Select originals again": "Znovu vybrat originály",
    "Reset the selection: keep one original of every group.":
        "Obnoví výběr: v každé skupině ponechá jeden originál.",
    "Move duplicates": "Přesunout duplicity",
    "Series of similar photos": "Série podobných fotek",
    "Select sharpest again": "Znovu vybrat nejostřejší",
    "Reset the selection: keep the sharpest photo(s) of every series.":
        "Obnoví výběr: v každé sérii ponechá nejostřejší fotky.",
    "Move rejected photos": "Přesunout vyřazené fotky",
    "Series {number}  ·  {count} photos  ·  {start}  ·  within {seconds} s":
        "Série {number}  ·  fotek: {count}  ·  {start}  ·  během {seconds} s",
    "Group without kept file": "Skupina bez ponechaného souboru",
    "Nothing to do": "Není co dělat",
    "All files are marked to keep.": "Všechny soubory jsou označené k ponechání.",
    "{count} file(s) were moved to \"{folder}\".\n\nCheck the folder and delete it when you "
    "are sure. Undo restores the files.":
        "Přesunuto souborů do „{folder}“: {count}.\n\nSložku zkontrolujte a smažte, až si "
        "budete jistí. Funkce Zpět soubory vrátí.",
    "Move red photos to the \"{folder}\" folder.": "Přesune červené fotky do složky „{folder}“.",
    "Group {number}  ·  {count} identical files  ·  {size} each":
        "Skupina {number}  ·  stejných souborů: {count}  ·  každý {size}",
    "Sharpness: {value}": "Ostrost: {value}",
    "Groups: {groups}  |  Files: {total}  |  Keep: {kept}  |  Move away: {moved}  |  "
    "Space freed: {size}":
        "Skupiny: {groups}  |  Soubory: {total}  |  Ponechat: {kept}  |  "
        "Přesunout: {moved}  |  Uvolní se: {size}",
    "Series: {groups}  |  Photos in series: {total}  |  Keep: {kept}  |  Move away: {moved}":
        "Série: {groups}  |  Fotek v sériích: {total}  |  Ponechat: {kept}  |  "
        "Přesunout: {moved}",
    "Move {count} file(s) to the folder \"{folder}\"?\n\nFolder: {path}\n\nNothing will be "
    "deleted. You can restore the files with Undo, or delete the folder yourself once you "
    "are happy with the result.":
        "Přesunout {count} soubor(ů) do složky „{folder}“?\n\nSložka: {path}\n\nNic se "
        "nesmaže. Soubory můžete vrátit funkcí Zpět, nebo složku sami smazat, až budete "
        "s výsledkem spokojení.",
    "Every group is the same photo or file saved more than once. Green files will be kept, "
    "red files will be moved to the folder \"{folder}\" inside the selected folder; nothing is "
    "deleted and Undo can restore them. Click a file to change it, right-click to open it.":
        "Každá skupina je stejná fotka nebo soubor uložený vícekrát. Zelené soubory zůstanou, červené se "
        "přesunou do složky „{folder}“ ve vybrané složce. Nic se nemaže a funkce Vrátit zpět je "
        "vrátí. Kliknutím výběr změníte, pravým tlačítkem soubor otevřete.",
    "Green photos will be kept. Red photos will be moved to the folder \"{folder}\" inside "
    "the selected folder; nothing is deleted and Undo can restore them. Click a photo to "
    "change it, right-click to open it.":
        "Zelené fotky zůstanou. Červené se přesunou do složky „{folder}“ ve vybrané složce. "
        "Nic se nemaže a funkce Vrátit zpět je vrátí. Kliknutím výběr změníte, pravým tlačítkem "
        "fotku otevřete.",
    "⚠ {count} group(s) without any kept file": "⚠ skupin bez ponechaného souboru: {count}",
    "In these groups no file is kept: {numbers}\n\nAll their files will be moved away. "
    "Continue?":
        "V těchto skupinách nezůstane žádný soubor: {numbers}\n\nVšechny jejich soubory "
        "se přesunou. Pokračovat?",
    "Some files cannot be moved because a file with the same name already exists in "
    "\"{folder}\":":
        "Některé soubory nelze přesunout, protože ve složce „{folder}“ už existuje soubor "
        "se stejným názvem:",
    "Taken: {date} ({source})": "Pořízeno: {date} ({source})",

    # --- setup page
    "Preparing...": "Připravuji...",
    "Cancel": "Zrušit",
    "Files will be renamed using the selected naming format.":
        "Soubory se přejmenují podle zvoleného formátu.",
    "Select folder with photos and videos...": "Vyberte složku s fotkami a videi...",
    "Path to the folder that will be scanned for supported media files.":
        "Cesta ke složce, ve které se budou hledat podporované soubory.",
    "Browse...": "Procházet...",
    "Open a folder picker and choose the input folder.":
        "Otevře výběr složky.",
    "Include subfolders": "Včetně podsložek",
    "Rename photos": "Přejmenovat fotky",
    "Rename files in the same folder using the photo date.":
        "Přejmenuje soubory ve stejné složce podle data pořízení.",
    "Organize photos": "Roztřídit fotky",
    "Keep original file names and place files into date-based folders.":
        "Ponechá původní názvy a roztřídí soubory do složek podle data.",
    "Rename and organize": "Přejmenovat a roztřídit",
    "Rename files by date and place them into date-based folders.":
        "Přejmenuje soubory podle data a roztřídí je do složek podle data.",
    "Remove similar photos (series)": "Odstranit podobné fotky (série)",
    "Find series of similar photos taken one after another and keep only the best one(s).":
        "Najde série podobných fotek pořízených po sobě a ponechá jen ty nejlepší.",
    "Remove duplicates": "Odstranit duplicity",
    "Find the same photo or video saved more than once, also in another size or quality, "
    "and keep only one copy.":
        "Najde stejnou fotku nebo video uložené vícekrát, i v jiné velikosti či kvalitě, "
        "a ponechá jen jednu kopii.",
    "Also find the same photo in another size or quality (e.g. sent via WhatsApp)":
        "Najít i stejnou fotku v jiné velikosti nebo kvalitě (např. poslanou přes WhatsApp)",
    "Photos are compared by their content, so also a smaller copy without the date is found. "
    "The version with the date and the highest resolution is kept.\n"
    "Photos with text or stickers added may count as the same photo too: check the preview. "
    "Comparing takes longer for many photos.":
        "Fotky se porovnávají podle toho, jak vypadají, takže se najde i zmenšená kopie bez "
        "data. Ponechá se verze s datem a největším rozlišením.\n"
        "Za stejnou fotku se může považovat i fotka s dopsaným textem nebo nálepkou: "
        "zkontrolujte náhled. U velkého množství fotek porovnání chvíli trvá.",
    "Group {number}  ·  the same photo in {count} versions":
        "Skupina {number}  ·  stejná fotka  ·  verzí: {count}",
    "Size: {size}": "Velikost: {size}",
    "Show only files with an uncertain date": "Zobrazit jen soubory s nejistým datem",
    "⚠ {count} file(s) have no date of capture. Their date is the date the file was last "
    "changed, which is often the day it was copied, downloaded or received (e.g. via "
    "WhatsApp), not the day it was taken. They are highlighted in the table.":
        "⚠ Souborů bez data pořízení: {count}. Jejich datum je datum poslední změny souboru, "
        "což bývá den, kdy byl soubor zkopírován, stažen nebo přijat (např. přes WhatsApp), "
        "a ne den, kdy byla fotka pořízena. V tabulce jsou zvýrazněné.",
    "{count} of them were saved at about the same time ({period}): they were "
    "probably received or copied at once, so their dates are most likely wrong.":
        "Z toho {count} se uložilo skoro najednou ({period}): nejspíš byly přijaté "
        "nebo zkopírované najednou, takže jejich datum je téměř jistě špatně.",
    "Comparing content of {name}": "Porovnávám obsah {name}",
    "Undo": "Vrátit zpět",
    "Restore the last rename or move operation using the backup file.":
        "Vrátí poslední přejmenování nebo přesun podle uložené zálohy.",
    "Shows the action currently selected above.": "Ukazuje akci vybranou výše.",
    "Preview": "Náhled",
    "Date (YYYYMMDD_001)": "Datum (RRRRMMDD_001)",
    "Date and time (YYYYMMDD_HHMMSS_001)": "Datum a čas (RRRRMMDD_HHMMSS_001)",
    "Short date (YYMMDD_001)": "Krátké datum (RRMMDD_001)",
    "Source and date (source_YYYYMMDD_001)": "Zdroj a datum (zdroj_RRRRMMDD_001)",
    "YEAR": "ROK",
    "YEAR / MONTH": "ROK / MĚSÍC",
    "YEAR / MONTH / DAY": "ROK / MĚSÍC / DEN",
    "Move files": "Přesunout soubory",
    "Move files to the target folders. Original files will no longer stay in the source folder.":
        "Přesune soubory do cílových složek. V původní složce nezůstanou.",
    "Copy files": "Kopírovat soubory",
    "Copy files to the target folders and keep the original files unchanged.":
        "Zkopíruje soubory do cílových složek a originály ponechá beze změny.",
    "YEAR creates folders like 2024. YEAR / MONTH creates folders like 2024/03.":
        "ROK vytvoří složky jako 2024. ROK / MĚSÍC vytvoří složky jako 2024/03.",
    "Organize actions can move or copy files into date-based folders.":
        "Třídění může soubory do složek podle data přesunout, nebo zkopírovat.",
    "Copy is safer because it keeps the original files untouched.":
        "Kopírování je bezpečnější, protože originály zůstanou nedotčené.",
    "YEAR creates folders like 2024. YEAR / MONTH / DAY creates folders like 2024/03/15.":
        "ROK vytvoří složky jako 2024. ROK / MĚSÍC / DEN vytvoří složky jako 2024/03/15.",
    "1 photo": "1 fotku",
    "2 photos": "2 fotky",
    "3 photos": "3 fotky",
    "Strict – almost identical photos only": "Přísná – jen téměř stejné fotky",
    "Normal (recommended)": "Běžná (doporučeno)",
    "Loose – also slightly different shots": "Volná – i trochu odlišné záběry",
    "3 seconds": "3 sekundy",
    "10 seconds": "10 sekund",
    "1 minute (recommended)": "1 minuta (doporučeno)",
    "5 minutes": "5 minut",
    "No limit": "Bez omezení",
    "This action restores the last rename or move operation (including moved series and "
    "duplicates).":
        "Tato akce vrátí poslední přejmenování nebo přesun (včetně přesunutých sérií "
        "a duplicit).",
    "Copy operations are not affected.": "Kopírování se netýká.",
    "Copy mode keeps original files unchanged, so undo is not needed.":
        "Při kopírování zůstávají originály beze změny, takže vracet není potřeba.",
    "Choose how files should be renamed.": "Zvolte, jak se mají soubory přejmenovat.",
    "The application tries to detect the source of files (WhatsApp, Signal, Messenger, "
    "screenshot, camera maker).\nIf detection fails, files will use the \"photo\" prefix.":
        "Aplikace se pokusí zjistit zdroj souborů (WhatsApp, Signal, Messenger, snímek "
        "obrazovky, výrobce fotoaparátu).\nPokud se to nepodaří, použije se předpona „photo“.",
    "Select input folder": "Vyberte složku",
    "Finding series": "Hledání sérií",
    "Finding duplicates": "Hledání duplicit",
    "Input folder": "Složka s fotkami",
    "Select the folder that contains the photos and videos you want to process.":
        "Vyberte složku s fotkami a videi, které chcete zpracovat.",
    "Action": "Akce",
    "Choose what the application should do with your files.":
        "Zvolte, co má aplikace se soubory udělat.",
    "Options": "Možnosti",
    "These options change depending on the selected action.":
        "Možnosti se mění podle vybrané akce.",
    "File operation": "Operace se soubory",
    "Choose whether files should be moved or copied.":
        "Zvolte, zda se mají soubory přesunout, nebo zkopírovat.",
    "Rename format": "Formát názvu",
    "Folder structure": "Struktura složek",
    "Choose how destination folders should be created.":
        "Zvolte, jak se mají vytvořit cílové složky.",
    "Choose how files should be renamed before being placed into folders.":
        "Zvolte, jak se mají soubory přejmenovat před zařazením do složek.",
    "Photos to keep from each series": "Kolik fotek z každé série ponechat",
    "The sharpest photos are pre-selected. You can change the selection in the preview.":
        "Předvyberou se nejostřejší fotky. Výběr můžete změnit v náhledu.",
    "Similarity": "Podobnost",
    "How similar photos must look to be considered one series.":
        "Jak moc si musí být fotky podobné, aby patřily do jedné série.",
    "Maximum time between photos": "Nejdelší odstup mezi fotkami",
    "Similar photos taken further apart are not joined into one series.":
        "Podobné fotky pořízené s větším odstupem se do jedné série nespojí.",
    "Undo restores the last supported operation.": "Vrátí poslední podporovanou operaci.",
    "Rename files using the full date and daily sequence number.":
        "Přejmenuje soubory podle celého data a pořadového čísla v rámci dne.",
    "Rename files using date, time, and daily sequence number.":
        "Přejmenuje soubory podle data, času a pořadového čísla v rámci dne.",
    "Rename files using the short date and daily sequence number.":
        "Přejmenuje soubory podle krátkého data a pořadového čísla v rámci dne.",
    "Rename files using detected source and date.":
        "Přejmenuje soubory podle zjištěného zdroje a data.",
    "Example:": "Příklad:",
    "Restore the last supported operation.": "Vrátí poslední podporovanou operaci.",
    "Missing folder": "Chybí složka",
    "Please select an input folder.": "Vyberte prosím složku s fotkami.",
    "Folder not found": "Složka nenalezena",
    "The selected folder does not exist.": "Vybraná složka neexistuje.",
    "Invalid folder": "Neplatná složka",
    "The selected path is not a folder.": "Vybraná cesta není složka.",
    "Reading dates": "Načítám data pořízení",
    "Step 1 of 3: reading dates": "Krok 1 ze 3: načítám data pořízení",
    "Step 3 of 3: creating previews": "Krok 3 ze 3: vytvářím náhledy",
    "No series found": "Žádné série",
    "Step 1 of 3: reading files": "Krok 1 ze 3: načítám soubory",
    "No duplicates found": "Žádné duplicity",
    "No files": "Žádné soubory",
    "No supported media files were found in the selected folder.":
        "Ve vybrané složce nebyly nalezeny žádné podporované fotky ani videa.",
    "Also process photos in all subfolders of the selected folder.\nRenamed files stay in "
    "their own subfolder. Organize actions move files from all subfolders into the date "
    "folders of the selected folder.\nFolders created by the application (\"{rejected}\", "
    "\"{duplicates}\") are skipped.":
        "Zpracuje i fotky ve všech podsložkách vybrané složky.\nPřejmenované soubory "
        "zůstanou ve své podsložce. Třídění přesune soubory ze všech podsložek do složek "
        "podle data ve vybrané složce.\nSložky vytvořené aplikací („{rejected}“, "
        "„{duplicates}“) se přeskakují.",
    "Photos are compared by their content. Nothing is deleted: rejected photos are moved to "
    "the folder \"{folder}\" and Undo can restore them. Videos are not analyzed.":
        "Fotky se porovnávají podle obsahu. Nic se nemaže: vyřazené fotky se přesunou do "
        "složky „{folder}“ a funkce Vrátit zpět je vrátí. Videa se neanalyzují.",
    "Finds photos and videos whose content is exactly the same, even when their names differ "
    "(e.g. IMG_0001.jpg and IMG_0001 (1).jpg). Nothing is deleted: extra copies are moved to "
    "the folder \"{folder}\" and Undo can restore them.":
        "Najde fotky a videa s úplně stejným obsahem, i když mají jiný název (např. "
        "IMG_0001.jpg a IMG_0001 (1).jpg). Nic se nemaže: nadbytečné kopie se přesunou do "
        "složky „{folder}“ a funkce Vrátit zpět je vrátí.",
    "One copy of each file is kept: preferably the one whose name does not look like a copy, "
    "otherwise the oldest one.\nTip: turn on \"Include subfolders\" to find the same photo "
    "stored in different folders.":
        "Z každého souboru zůstane jedna kopie: přednostně ta, jejíž název nevypadá jako "
        "kopie, jinak ta nejstarší.\nTip: zapněte „Včetně podsložek“, abyste našli stejnou "
        "fotku uloženou v různých složkách.",
    "Selected action: {action}": "Vybraná akce: {action}",
    "Find series": "Najít série",
    "Analyze photos and show series of similar photos. No files are changed.":
        "Zanalyzuje fotky a ukáže série podobných fotek. Žádné soubory se nezmění.",
    "Analysis error": "Chyba analýzy",
    "Find duplicates": "Najít duplicity",
    "Compare files and show duplicates. No files are changed.":
        "Porovná soubory a ukáže duplicity. Žádné soubory se nezmění.",
    "Create a preview of planned operations before files are changed.":
        "Vytvoří náhled plánovaných operací, ještě než se soubory změní.",
    "Step 2 of 3: comparing photos": "Krok 2 ze 3: porovnávám fotky",
    "Analyzed photos: {count}\n\nNo series of similar photos were found with the current "
    "settings.":
        "Zanalyzováno fotek: {count}\n\nS aktuálním nastavením nebyly nalezeny žádné série "
        "podobných fotek.",
    "Step 2 of 3: comparing files": "Krok 2 ze 3: porovnávám soubory",
    "Checked files: {count}\n\nNo duplicates were found.":
        "Zkontrolováno souborů: {count}\n\nNebyly nalezeny žádné duplicity.",
    "An error occurred during analysis:\n\n{error}": "Při analýze došlo k chybě:\n\n{error}",

    # --- time correction dialog
    "+ moves the time later, − moves it earlier.": "+ posune čas později, − dříve.",
    " d": " d",
    " h": " h",
    " min": " min",
    "Time correction": "Oprava času",
    "Use this when a camera had a wrongly set clock, for example after a battery change, or "
    "it was not switched to summer time or to the time zone of a trip.\nTip: find a photo of "
    "the same moment taken with a phone and compare the times.\n\nThe corrected time is used "
    "only for the new names and folders. The files themselves (including EXIF) are not "
    "changed.":
        "Použijte, když měl fotoaparát špatně nastavené hodiny, například po výměně baterie, "
        "nebo nebyl přepnutý na letní čas či na časové pásmo dovolené.\nTip: najděte fotku "
        "stejného okamžiku z mobilu a porovnejte časy.\n\nOpravený čas se použije jen pro "
        "nové názvy a složky. Samotné soubory (včetně EXIF) se nemění.",
    "Camera": "Fotoaparát",
    "Files": "Souborů",
    "Taken (original time)": "Pořízeno (původní čas)",
    "Shift": "Posun",
    "First photo after correction": "První fotka po opravě",
    "Apply": "Použít",
    "Reset all": "Vynulovat vše",
    "Without camera info (videos, edited photos, screenshots)":
        "Bez údaje o fotoaparátu (videa, upravené fotky, snímky obrazovky)",

    # --- main window and undo
    "Undo was not performed.\n\nPossible reasons:\n- the backup file is empty\n"
    "- the last operation used copy mode\n- files were already restored\n"
    "- undo detected a problem and stopped safely":
        "Vrácení nebylo provedeno.\n\nMožné důvody:\n- záloha je prázdná\n"
        "- poslední operace byla kopírování\n- soubory už byly vráceny\n"
        "- byl zjištěn problém a vracení se bezpečně zastavilo",
    "Ready": "Připraveno",
    "Executing file operations...": "Provádím operace se soubory...",
    "Execution completed successfully": "Provádění bylo úspěšně dokončeno",
    "The backup file was not found.\n\nUndo cannot continue because there is no saved "
    "operation to restore.":
        "Záloha nebyla nalezena.\n\nNení uložena žádná operace, kterou by šlo vrátit.",
    "The backup file format is not supported.\n\nIt may have been created by an older "
    "version of the application.":
        "Formát zálohy není podporován.\n\nMožná ji vytvořila starší verze aplikace.",
    "The backup file is incomplete.\n\nUndo cannot continue safely because important "
    "information is missing.":
        "Záloha je neúplná.\n\nVracení nemůže bezpečně pokračovat, protože chybí důležité "
        "údaje.",
    "The backup file is incomplete.\n\nUndo cannot continue safely because the operation "
    "list is missing.":
        "Záloha je neúplná.\n\nVracení nemůže bezpečně pokračovat, protože chybí seznam "
        "operací.",
    "The backup file is damaged or was modified manually.\n\nUndo cannot continue safely.":
        "Záloha je poškozená nebo byla ručně upravena.\n\nVracení nemůže bezpečně pokračovat.",
    "The backup file is incomplete or was modified manually.\n\nUndo cannot continue safely.":
        "Záloha je neúplná nebo byla ručně upravena.\n\nVracení nemůže bezpečně pokračovat.",
    "The backup file contains invalid file paths.\n\nUndo cannot continue safely.":
        "Záloha obsahuje neplatné cesty k souborům.\n\nVracení nemůže bezpečně pokračovat.",
    "The backup file contains inconsistent folder data.\n\nUndo cannot continue safely.":
        "Záloha obsahuje nekonzistentní údaje o složkách.\n\nVracení nemůže bezpečně "
        "pokračovat.",
    "The backup file contains inconsistent rename data.\n\nUndo cannot continue safely.":
        "Záloha obsahuje nekonzistentní údaje o přejmenování.\n\nVracení nemůže bezpečně "
        "pokračovat.",
    "The backup file contains an unsupported operation type.\n\nUndo cannot continue safely.":
        "Záloha obsahuje nepodporovaný typ operace.\n\nVracení nemůže bezpečně pokračovat.",
    "Rename in place": "Přejmenování na místě",
    "Move into folders": "Přesun do složek",
    "Copy into folders": "Kopírování do složek",
    "Confirm undo": "Potvrzení vrácení",
    "Undo could not be completed safely.\n\nTechnical details:\n{details}":
        "Vracení se nepodařilo bezpečně dokončit.\n\nTechnické podrobnosti:\n{details}",
    "Nothing to undo": "Není co vracet",
    "There is no saved operation that could be restored.":
        "Není uložena žádná operace, kterou by šlo vrátit.",
    "Found {count} series of similar photos": "Nalezeno sérií podobných fotek: {count}",
    "Found {count} groups of duplicates": "Nalezeno skupin duplicit: {count}",
    "Do you really want to restore the last operation?\n\nOperation: {operation}\n"
    "Folder: {folder}\nFiles: {count}":
        "Opravdu chcete vrátit poslední operaci?\n\nOperace: {operation}\n"
        "Složka: {folder}\nSouborů: {count}",
    "Undo completed": "Vráceno",
    "The last operation was restored successfully.": "Poslední operace byla úspěšně vrácena.",
    "Undo completed successfully": "Vrácení proběhlo úspěšně",
    "Undo not performed": "Vrácení neproběhlo",
    "Undo was not performed": "Vrácení nebylo provedeno",
    "Undo failed": "Vrácení selhalo",
    "Preview loaded with {count} conflict(s)": "Náhled načten, konfliktů: {count}",
    "Preview loaded: {count} operations": "Náhled načten, operací: {count}",
    # --- trips by location
    "Trip": "Výlet",
    "Sort trips by location": "Roztřídit výlety podle místa",
    "Move photos from trips and holidays into folders named after the place, e.g. "
    "\"2024-08 Český Krumlov\". Photos taken at home stay where they are.":
        "Přesune fotky z výletů a dovolených do složek pojmenovaných podle místa, např. "
        "„2024-08 Český Krumlov“. Fotky z domova zůstanou, kde jsou.",
    "Keep original names": "Ponechat původní názvy",
    "Home is found automatically (the place where you take photos on most days). Trips are "
    "found from the GPS position of photos; videos and photos without position are added to "
    "a trip by the time they were taken.":
        "Domov se najde automaticky (místo, kde fotíte v nejvíce dnech). Výlety se poznají "
        "podle polohy (GPS) fotek; videa a fotky bez polohy se k výletu přiřadí podle času "
        "pořízení.",
    "Finding trips": "Hledání výletů",
    "Minimum distance from home": "Nejmenší vzdálenost od domova",
    "Photos taken closer to home are considered home photos and are not moved.":
        "Fotky pořízené blíž k domovu se berou jako fotky z domova a nepřesouvají se.",
    "Minimum files in a trip": "Nejméně souborů ve výletu",
    "Smaller groups of photos away from home stay where they are.":
        "Menší skupiny fotek mimo domov zůstanou, kde jsou.",
    "Step 1 of 2: reading dates and positions": "Krok 1 ze 2: načítám data a polohy",
    "Step 2 of 2: finding trips and place names": "Krok 2 ze 2: hledám výlety a názvy míst",
    "No trips found": "Žádné výlety",
    "None of the photos contains a GPS position, so trips cannot be found.":
        "Žádná fotka nemá polohu (GPS), takže výlety nelze najít.",
    "Home: {home} – {count} photos taken at home stay where they are.\nTrips found: {trips}: {list}":
        "Domov: {home} – fotky z domova ({count}) zůstanou, kde jsou.\n"
        "Nalezené výlety ({trips}): {list}",
    "Photos with position: {gps}\nHome: {home} ({count} photos)\n\nNo trips were found with the "
    "current settings.":
        "Fotek s polohou: {gps}\nDomov: {home} (fotek: {count})\n\nS aktuálním nastavením "
        "nebyly nalezeny žádné výlety.",
    "{folder} ({count})": "{folder} ({count})",
}
