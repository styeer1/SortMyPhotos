# SortMyPhotos

Free offline Windows app that sorts photos and videos into folders by date and place.

SortMyPhotos scans a folder with photos and videos and sorts them into folders by date. It recognises trips and names their folders after the place, suggests the sharpest of similar shots and finds duplicates, even copies received through WhatsApp. It can rename the files too.

The application is designed to be safe and transparent. Every operation can be previewed before execution, and a backup file is created to allow undoing the last operation.

**Website:** [sortmyphotos.eu](https://sortmyphotos.eu/en/) ([česky](https://sortmyphotos.eu/))

---

# Download

Download the Windows installer from the [latest release](https://github.com/styeer1/SortMyPhotos/releases/latest).
See [CHANGELOG.md](CHANGELOG.md) for what is new.

To run from source (Python 3.13):

```
pip install -r requirements.txt
python app.py
```

---

# Screenshots

<p>
  <img src="docs/screenshot_setup.png" width="49%" alt="SortMyPhotos – choosing an action" />
  <img src="docs/screenshot_trips_preview.png" width="49%" alt="SortMyPhotos – preview of sorting trips by location" />
  <img src="docs/screenshot_series.png" width="49%" alt="SortMyPhotos – series of similar photos, the sharpest one is kept" />
  <img src="docs/screenshot_duplicates.png" width="49%" alt="SortMyPhotos – the same photo in another size or quality" />
</p>

*Left: choosing an action. Right: preview of sorting trips by location – every trip goes into a folder named after the place.*

---

# Features

### Organize photos

Move or copy files into date-based folders.

Supported folder structures:

```
YEAR
YEAR / MONTH
YEAR / MONTH / DAY
```

Example:

```
2024/
2024/03/
2024/03/21/
```

Files can be either:

* moved to new folders
* copied while keeping the originals

---

### Sort trips by location

Moves photos from trips and holidays into folders named after the place,
for example:

```
2024-08 Horní Planá/
2025-08 Svoboda nad Úpou, Karpacz/
2025-07-08 Praha/
2025-07-24 Praha/
```

* **Home** is found automatically: the place where you take photos on the most
  different days. Photos taken at home are not moved.
* A **trip** is a sequence of photos taken further than the minimum distance
  from home (default 30 km). A photo taken at home in between, or a pause
  longer than 36 hours, ends the trip, so Prague in January and Prague in
  September are two different folders.
* Trips with fewer files than the minimum (default 6) stay where they are.
* **Videos** and camera photos without GPS are added to a trip by the time
  they were taken. Screenshots and photos received in chat apps are not.
* The folder is named after the place where most of the trip's photos were
  taken (a second place is added when it has at least a quarter of the
  photos). When a month and place repeat, the full date is used.
* File names follow the selected rename format (or the original names are kept).
* Place names are found **offline** from bundled GeoNames data (towns and
  villages with at least 1000 inhabitants, in the Czech Republic and Slovakia
  all villages); photo positions are never sent anywhere. Well-known foreign
  cities get Czech names (Vídeň, Drážďany).
* A trip already sorted into its folder (`YYYY-MM ...`) keeps that folder when
  sorting again, also when you renamed it, e.g. to `2024-08 Šumava`.
* Move or copy; Undo works for move.

Command line example:

```
python -m cli.main --action trips --path "D:\Photos" --subfolders --min-distance 30 --min-photos 6 --rename
```

Place data: © GeoNames (https://www.geonames.org/), CC BY 4.0, see
`assets/GEONAMES_LICENSE.txt`. Regenerate with `tools/build_places.py`.

---

### Remove similar photos (series)

When you take many photos in a row (for example 10 photos in 3 seconds),
the application finds them and keeps only the best one or two.

* Photos are compared **by their content**: every photo gets a small
  fingerprint of how it looks, so similar photos are recognized even when
  their names or dates differ slightly.
* Only photos taken one after another form a series. The maximum time
  between them can be set (3 s, 10 s, 1 minute, 5 minutes or no limit).
* Similarity can be set to *strict*, *normal* or *loose*.
* The sharpest photos are pre-selected to keep. In the preview you see all
  series with thumbnails; click a photo to keep or reject it, right-click to
  open it in full size.
* **Nothing is deleted.** Rejected photos are moved to the folder
  `_Vyřazené série` inside the selected folder. Undo restores them; when you
  are happy with the result, delete the folder yourself.
* Videos are not analyzed.

Command line example:

```
python -m cli.main --action series --path "D:\Photos\Holiday" --keep 2 --similarity normal --max-gap 60
```

---

### Remove duplicates

Finds photos and videos with exactly the same content (the same file saved
more than once), even when their names differ, e.g. `IMG_0001.jpg` and
`IMG_0001 (1).jpg`.

* Files are compared by size and then by a SHA-256 hash of their content.
* With **Also find the same photo in another size or quality** (on by default)
  also copies sent via WhatsApp or Messenger are found: they are smaller, saved
  with a lower quality and usually have no date. Photos are compared by their
  content (a 256-bit fingerprint of a tiny version of the image). The version
  with the date and the highest resolution is kept; two photos with different
  dates (two shots of a series) are never joined. Photos with added text or
  stickers may count as the same photo too, so check the preview.
* One copy of each file is kept: preferably the one whose name does not look
  like a copy (`(1)`, `- Copy`, `- kopie`), otherwise the oldest one.
  The selection can be changed in the preview.
* **Nothing is deleted.** Extra copies are moved to the folder `_Duplicity`
  (their subfolder path is kept inside it). Undo restores them.
* Turn on **Include subfolders** to find the same photo stored in different folders.

Command line example:

```
python -m cli.main --action duplicates --path "D:\Photos" --subfolders --similar
```

---

### Rename photos

Rename files using their photo date.

Supported formats:

* `Date (YYYYMMDD_001)`
* `Date and time (YYYYMMDD_HHMMSS_001)`
* `Short date (YYMMDD_001)`
* `Source and date (source_YYYYMMDD_001)`

Examples:

```
20240321_001.jpg
20240321_153045_001.jpg
240321_001.jpg
iphone_20240321_001.jpg
whatsapp_20240321_001.jpg
```

---

### Rename and organize

Combine both operations:

* rename files
* place them into date-based folders

Example result:

```
2024/03/21/20240321_001.jpg
2024/03/21/20240321_002.jpg
```

---

### Include subfolders

The **Include subfolders** option processes files in all subfolders of the
selected folder:

* *Rename photos* renames files inside their own subfolder; every folder has
  its own numbering (`_001`, `_002`, ...).
* *Organize* actions move or copy files from all subfolders into the date
  folders of the selected folder.
* Series are searched within each folder separately.
* Folders created by the application (`_Vyřazené série`, `_Duplicity`) and
  system folders are skipped.

Command line: add `--subfolders`.

---

### Time correction

When a camera had a wrongly set clock (not switched to summer time, wrong
date after a battery change, home time zone on a holiday abroad), click
**Time correction...** in the preview. The dialog lists all cameras found in
the folder with their photo count and date range, and lets you shift the
time of each camera (days, hours, minutes). The preview is updated
immediately.

The corrected time is used only for the new names and folders. The files
themselves, including their EXIF data, are not changed. The log shows the
correction (e.g. `[EXIF +1:00]`).

Command line:

```
python -m cli.main --path "D:\Photos" --list-cameras
python -m cli.main --action rename --path "D:\Photos" --time-shift "Canon EOS 450D=+1:00"
python -m cli.main --action rename --path "D:\Photos" --time-shift -0:30
```

A shift without a camera name applies to all files.

---

### Language

The application is available in **Czech** and **English**. The language is
chosen automatically from the Windows language and can be switched in the top
right corner of the main window. The environment variable
`SORTMYPHOTOS_LANG=cs` or `en` overrides the automatic choice.

---

### Source detection

The application can automatically detect the source of some files.

Supported sources:

* WhatsApp
* Signal
* Messenger
* Screenshots
* Camera manufacturer (iPhone, Samsung, Xiaomi, etc.)

Examples:

```
whatsapp_20240321_001.jpg
signal_20260314_001.jpg
messenger_20240321_001.jpg
screenshot_20240321_001.png
iphone_20240321_001.jpg
photo_20240321_001.jpg
```

If the source cannot be detected, the prefix `photo` is used.

---

### Preview before execution

All operations are displayed in a preview table before they are applied.

The preview shows:

* original file name
* new file name
* detected date
* date source (EXIF or file date)
* target folder
* operation status

This allows you to verify everything before modifying any files.

---

### Undo last operation

The application can restore the previous state after the last operation.

Undo is supported for:

* rename operations
* move operations

Undo is **not needed for copy mode**, because the original files remain unchanged.

Undo uses a backup file created during execution.

The backup (`rename_backup.json`) and the log (`rename_log.txt`) are stored in:

```
%LOCALAPPDATA%\SortMyPhotos\
```

so undo keeps working after the application is closed.

* A copy operation does not replace the backup, so the last rename/move stays undoable.
* After a successful undo the backup is renamed to `rename_backup.json.undone`, so the same undo cannot run twice.

---

# Supported file types

### Images

```
.jpg
.jpeg
.png
.webp
.heic
.heif
.bmp
.tiff
.tif
```

### Videos

```
.mp4
.mov
.avi
.mkv
.m4v
.3gp
.mpg
.mpeg
```

---

# Date detection

The application tries to determine the correct date using the following priority:

1. EXIF metadata (preferred) – the capture date (`DateTimeOriginal`) first, then `DateTimeDigitized`, and only then the modification date `DateTime` written by editors
2. Video metadata – the recording date stored in MP4, MOV, M4V and 3GP files (converted from UTC to local time)
3. Date in the file name – for example `IMG-20240321-WA0001.jpg` (WhatsApp), `Screenshot_20240321-153045.png`, `signal-2024-03-21-153045.jpg`, `20240321_153045.jpg`, `PXL_20240321_153045123.jpg`
4. File modification date

HEIC/HEIF photos (iPhone) need the optional `pillow-heif` package to read EXIF:

```
pip install pillow-heif
```

Without it, HEIC files use the file modification date.

The preview shows whether the date came from:

```
EXIF
VIDEO
NAME
FILE
```

---

# Safety features

SortMyPhotos includes several safety mechanisms:

* preview before execution
* conflict detection
* duplicate name protection
* backup file for undo
* automatic stopping if a risky situation is detected
* if an operation fails in the middle (for example a file is open in another program), all changes made so far are reverted automatically
* execution is refused if files changed after the preview was created
* copy mode never overwrites existing files

A log file is also created for every execution.

---

# How to use

1. Select an **input folder** containing photos or videos.
2. Turn on **Include subfolders** if needed.
3. Choose the desired **action**.
4. Adjust the **options** if necessary.
5. Click **Preview** (or **Find series** / **Find duplicates**).
6. Review the planned operations; use **Time correction...** if a camera had a wrong clock.
7. Click **Execute** to apply the changes.

---

# Technologies

The application is built using:

* Python
* PySide6 (Qt GUI)
* Pillow (EXIF metadata reading)

---

# License

SortMyPhotos is free software under the [MIT License](LICENSE).

Place data: © GeoNames (https://www.geonames.org/), CC BY 4.0.
