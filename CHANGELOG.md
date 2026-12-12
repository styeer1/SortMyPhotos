# Changelog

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
