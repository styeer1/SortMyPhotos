# Changelog

## 1.5

* The preview warns about files without a date of capture (their date is only
  the file change date, often the day they were received or copied) and
  highlights them; files saved at about the same time are pointed out, and
  a checkbox shows only these files.
* More exact place names: all villages in the Czech Republic and Slovakia were
  added (for example Stříbrná Skalice instead of Sázava). The place data grew
  by 0.2 MB.
* Sort trips by location: a trip already sorted into its folder
  (`YYYY-MM ...`) keeps that folder, also when it was renamed.

## 1.4

* Remove duplicates now also finds the same photo in another size or quality,
  for example a copy sent via WhatsApp or Messenger. Photos are compared by
  their content; the version with the date and the highest resolution is kept.
  Two photos with different dates are never joined. The option can be turned
  off; on the command line use `--similar`.
* The preview shows the resolution and file size of every version.
* The action is now called **Remove duplicates**.
* Fixed: in the dark Windows theme the text on photo tiles was hard to read.

## 1.3.1

* Sort trips by location: a trip folder is now created inside the folder
  where most of its photos already are (for example `2024\2024-08 Horní Planá`
  when the photos are sorted by year).

## 1.3

* New action **Sort trips by location**: photos from trips and holidays are
  moved into folders named after the place (offline place names from GeoNames).
* Home is detected automatically; photos taken at home are not moved.
* Videos and camera photos without GPS join a trip by the time they were taken.

## 1.1 and 1.2

* Remove similar photos (series) by comparing their content.
* Remove exact duplicates.
* Include subfolders.
* Time correction per camera.
* Date from file names (WhatsApp, Signal, screenshots, Pixel ...) and from
  video metadata (MP4, MOV, M4V, 3GP).
* Czech user interface.
* HEIC/HEIF support with `pillow-heif`.

## 1.0

* First version: rename photos and videos by date, organize them into
  date-based folders, preview before execution and undo.
