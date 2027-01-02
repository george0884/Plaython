<div align="center">

<img src="docs/icon.svg" alt="" width="96">

# Plaython

**All your music. All your videos. One free player for Linux.**

[![Version](https://img.shields.io/github/v/release/george0884/Plaython?label=version&color=3fa3ff)](https://github.com/george0884/Plaython/releases/latest)
[![GPL-3.0 license](https://img.shields.io/badge/license-GPL--3.0-3fa3ff)](LICENSE)

[Español](README.md) ·
[Website with demo](https://george0884.github.io/Plaython/en/) ·
[Install](#installation) ·
[Downloads](https://github.com/george0884/Plaython/releases/latest)

![Album library](docs/en/noche.webp)

</div>

The library of Windows Media Player, the shortcuts and classic feel of Winamp, and the video tools of VLC, in a single
program.

## Installation

| System | How | New versions |
| --- | --- | --- |
| Debian 12+, Ubuntu 24.04+ and derivatives | [apt repository](#debian-ubuntu-and-derivatives) | With your system updates |
| Ubuntu 24.04, 26.04, 26.10 and derivatives | [Launchpad PPA](#ubuntu-ppa) | With your system updates |
| Fedora, openSUSE and others | [AppImage](#other-distributions) | The program tells you |
| Arch and derivatives | [`.pkg.tar.zst` package](#other-distributions) | The program tells you |
| Any of them | [From source](#from-source) | With `git pull` |

### Debian, Ubuntu and derivatives

From Debian 12 and Ubuntu 24.04 on (also Kubuntu, Linux Mint 22, Pop!_OS, KDE neon...), on 64-bit computers:

```bash
sudo apt update && sudo apt install -y curl
sudo install -d -m 0755 /etc/apt/keyrings
curl -fsSL https://george0884.github.io/Plaython/plaython.gpg | sudo tee /etc/apt/keyrings/plaython.gpg > /dev/null
curl -fsSL https://george0884.github.io/Plaython/plaython.sources | sudo tee /etc/apt/sources.list.d/plaython.sources > /dev/null
sudo apt update && sudo apt install plaython
```

New versions arrive with your system updates. If you installed it earlier with `./install.sh`, remove that copy with
`./install.sh --uninstall`: it would take priority over this one. Your library and settings are kept.

### Ubuntu: PPA

A shorter way for Ubuntu 24.04, 26.04, 26.10 and their derivatives, using the
[Launchpad PPA](https://launchpad.net/~theonex/+archive/ubuntu/plaython):

```bash
sudo add-apt-repository ppa:theonex/plaython
sudo apt install plaython
```

Choose one of the two. On Debian, use the repository above.

### Other distributions

From the [latest release](https://github.com/george0884/Plaython/releases/latest):

- **AppImage**, for any recent distribution (glibc 2.39 or later: Fedora 40, openSUSE Tumbleweed...). Make it executable
  (`chmod +x Plaython-*.AppImage`) and open it. The first time, it offers to install itself as an application: it appears
  in the menu and under “Open with…”, no password needed. You can also do it from **Help → Install as an application**.
- **Arch** and derivatives: download the `.pkg.tar.zst` and install it with `sudo pacman -U plaython-*.pkg.tar.zst`.

With these, the program tells you when there is a new version. To find out, it asks GitHub once a day, without sending
any of your data. You can turn it off in **Help → Notify me of new versions**.

### From source

For Debian 12, Ubuntu 24.04, Arch, Fedora, their derivatives and later versions:

```bash
git clone https://github.com/george0884/Plaython
cd Plaython
./install.sh
```

To update, run `git pull` and `./install.sh`. To uninstall, run `./install.sh --uninstall`, which keeps your library and
settings.

On Fedora, some formats need the RPM Fusion codecs.

## What it does

**Library.** Songs, artists, albums, genres and videos, with a search that ignores accents and case. Also by folder,
just as on the disk. Favorites, most played, M3U playlists and a tag editor for one track or a hundred. If the cover is missing, it looks for it online.

**Music.** MP3, FLAC, OGG, Opus, M4A, WMA, WAV and almost any other format, plus radio from all over the world. Gapless, or with a 2 to
12 second crossfade. Drag to reorder the queue. Synced lyrics follow the song, and the volume can stay even from
one to the next.

**Sound.** 31-band equalizer with a curve and your own presets, surround for headphones, 5.1 and 7.1, and Dolby and DTS
decoded or sent straight to the receiver. Under the title you can see the format, quality, bitrate and channels.

**Video.** MP4, MKV, AVI, WebM, MOV, WMV and more, with hardware acceleration. Subtitles, audio tracks, chapters, picture
settings, frame stepping and screenshots. Each video resumes where you left off, the time bar shows a thumbnail of the
scene, and the floating window stays on top while you do something else. Volume goes up to 200%.

It also opens DVD and Blu-ray discs, changes the font, color and outline of subtitles or finds them online, and sends what
you are watching to the TV over DLNA or Chromecast.

**Private.** Keep files encrypted behind a password, start a session that records nothing, or set a PIN so kids can watch
a video without touching anything else.

**Your way.** Nine themes, light and dark, that combine with eight colors (**View → Theme** and **View → Color**). Five
visualizations, compact mode and full screen. Speed from 0.5× to 2×, A-B loop, sleep timer and media keys. Open it and
pick up where you left off.

**In your language.** Spanish and English, in **View → Language**. [Want to add yours?](TRANSLATING.md)

![Song cover with its synced lyrics beside it](docs/en/lyrics.webp)

| Sunset | Sepia |
| --- | --- |
| ![Sunset theme](docs/en/atardecer.webp) | ![Sepia theme](docs/en/sepia.webp) |

| Thumbnail on the time bar | Floating window |
| --- | --- |
| ![Video with a thumbnail of another scene](docs/en/video.webp) | ![Floating window on top of a document](docs/en/floating.webp) |

![31-band equalizer with its curve](docs/en/equalizer.webp)

## Usage

Open it from the applications menu or from the terminal:

```bash
plaython                          # restores the last session
plaython song.mp3 ~/Videos        # files, folders, M3U playlists or URLs
```

| Key | Action |
| --- | --- |
| `Z` `X` `C` `V` `B` | Previous, play, pause, stop and next |
| `Space` | Play or pause |
| `Shift` + `←` `→` | Skip 10 seconds |
| `Ctrl` + `↑` `↓` | Volume |
| `F` or `F11` | Full screen |
| `,` `.` | Previous and next frame |
| `Ctrl+R` | Set and repeat an A-B loop |
| `Ctrl+E` | Equalizer |
| `Ctrl+K` | Next visualization |
| `Ctrl+2` | Show the current song |
| `Ctrl+5` | Show or hide the song lyrics |
| `Ctrl+I` | Picture and sync |
| `Ctrl+T` | Send to TV |
| `Ctrl+Shift+L` | Kids lock |
| `Ctrl+3` | Compact mode |
| `Ctrl+4` | Floating window |
| Wheel over the video | Volume |
| Drag over the video | Skip forward or back |
| `Ctrl+F` | Search |

## Equalizer, surround and Dolby

They have buttons next to the volume: **EQ** opens the equalizer, and **Surround**, **Dolby** and **DTS** open their
options. They light up when they are on; Dolby and DTS are filled with color when the current track uses them.

- **Equalizer**: 31 third-octave bands, or 15 and 10 if you prefer something simpler. Move the sliders or drag over the
  curve to draw it; double-click sets a band to zero. **Save…** keeps your curve under a name, and **Prevent distortion**
  lowers the volume by exactly as much as the curve boosts it.
- **Surround sound → Headphones** places virtual speakers around you. **5.1** and **7.1 speakers** spread stereo over all
  the speakers; multichannel sound plays as is.
- **Dolby** and **DTS → Decode in Plaython** works on any computer. Dolby Atmos plays its regular channels, without the
  height objects: no free decoder can interpret them.
- **Dolby** and **DTS → Straight to the receiver** sends the untouched signal to a soundbar or receiver, which can play
  full Atmos over HDMI. Volume, equalizer and surround are then adjusted there, and there is no crossfade. The HDMI or
  optical output must be the system default and have those formats enabled (in PulseAudio and PipeWire, with
  `pavucontrol`, under **Output Devices → Advanced**).

## Discs, TV, lyrics and subtitles

- **DVD and Blu-ray:** **File → Open disc**. The disc menu is shown with mpv 0.42 or later; with an older one, you choose
  the title from a list. Commercial discs are usually protected: reading them takes `libdvdcss` or Blu-ray keys, which
  Plaython doesn't include and which depend on your system and your country's laws.
- **Send to TV:** **Playback → Send to TV**. The TV and the computer must be on the same network, and the firewall must
  let the connection in. The file is sent as is: if the TV doesn't support the format, it won't open it.
- **Lyrics:** first it uses those in the file, or an `.lrc` or `.txt` with the same name. With **View → Look for lyrics
  online** turned on, missing ones come from [LRCLIB](https://lrclib.net/). If the file
  doesn't name the artist, it searches by title and length.
- **Online subtitles:** they come from [OpenSubtitles](https://www.opensubtitles.com/en/consumers), which asks for a free API
  key. Create it once in your account and paste it in the search window.

## Radio

In **Radio**, in the left panel, choose a country to see its stations, most listened first. Then narrow them down by
province or state, city, AM or FM, genre or name, and mark yours with ♥.

- They play over the internet: no antenna or receiver needed.
- The list comes from [Radio Browser](https://www.radio-browser.info/), a directory kept by its community. Many stations
  don't give their province: look for them by name, or with **No province given**. The frequency is taken from the
  station's name, so it may be missing.
- The song on air shows up only if the station announces it.
- Open a station that isn't on the list with **File → Open URL**.

## Private files

**File → Private → Make files private** encrypts each file with AES-256, checks the copy and deletes the original. They
can only be seen in Plaython, with the password, and never touch the disk unencrypted while playing.

- **If you forget the password there is no way to recover them**, not even by asking here. Keep a copy of what matters.
- Deleting a file doesn't always remove its contents from the disk, especially on an SSD. If that worries you, encrypt the
  whole disk too.
- They are in `~/.local/share/plaython/privado`. To move to another computer, copy that whole folder.

The kids lock prevents stray taps in Plaython, but not switching to another program.

## Privacy

Plaython collects no data: no analytics, ads, accounts or trackers. Your library, playlists and settings stay on your
computer.

On its own, it only goes online for the following, and you can turn all of it off:

- **Looking for missing covers:** it sends the artist and album (or title) to [MusicBrainz](https://musicbrainz.org/), and
  downloads the image from [Cover Art Archive](https://coverartarchive.org/). Turn it off in **View → Look for covers
  online**.
- **Looking for lyrics:** off by default. It sends the artist, title, album and length to LRCLIB.
- **Radio:** when you choose a country, it asks Radio Browser for its list of stations, and when you listen to one it
  connects to it. Plaython does not detect where you are. If the station says what song is on, its cover and lyrics are
  looked up just like those of your files.
- **Telling you about new versions:** it asks GitHub for the latest one once a day. Turn it off in **Help → Notify me of
  new versions**. With apt it doesn't ask, because the system already tells you.

When you search for subtitles, it sends the title and a fingerprint of the video to OpenSubtitles, with your key. The key
and user name stay in the settings on your computer; the password is not saved. When you send to the TV, the file goes
straight to it over your network. In a private session it doesn't look for covers or lyrics, and it never sends anything
about private files.

As with any connection, those services see your IP address and the Plaython version. If you open an internet address to
play it, Plaython connects to it.

To know how much it is used, the author only looks at the public download counters on GitHub and Launchpad.

## Bugs and ideas

Open an [issue on GitHub](https://github.com/george0884/Plaython/issues) or write on
[Telegram](https://t.me/The_One_Ultimate_X). It helps to say which distribution you use and what `plaython --version`
shows.

## Donate

Plaython is free and has no ads. If you enjoy it, you can [help it keep growing](https://george0884.github.io/Plaython/en/#donar).

## License

[GPL-3.0](LICENSE) © 2026 Oldtheone

You can use it, study it, change it and share it. If you share a modified version, the license asks you to keep the
copyright notice, say that you changed it and when, and publish its code under the same license.

The projects it uses, their authors, their licenses and where to find their code: [CREDITOS.md](CREDITOS.md). Dolby, DTS
and the other names are trademarks of their owners, who are not affiliated with Plaython.

Made in Argentina by [Oldtheone](https://george0884.github.io/).
