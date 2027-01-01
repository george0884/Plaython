# Translating Plaython

Plaython is written in Spanish, and each language is one file in [`plaython/idiomas/`](plaython/idiomas/): `en.po` is
English. Anything not translated yet shows up in English, so a language can start small. Once its file is there, it
appears in **View → Language**; nothing else has to change.

You don't need to know how to program:

1. Copy [`plaython.pot`](plaython/idiomas/plaython.pot) to `xx.po`, where `xx` is your language code (`pt`, `fr`,
   `de`...). With gettext installed, `bash idiomas.sh xx` does it for you.
2. Open it with [Poedit](https://poedit.net/) or any text editor, and fill in the `msgstr` lines. If you don't read
   Spanish, keep `en.po` open next to it: the texts are in the same order.
3. Send it in a [pull request](https://github.com/george0884/Plaython/pulls), or attach it to an
   [issue](https://github.com/george0884/Plaython/issues).

Three things to keep as they are:

- Words in braces, such as `{name}`: the program replaces them.
- Tags, such as `<b>` and `<br>`.
- The `&` in menus: it goes before the letter that opens the menu with Alt, and two menus can't share a letter.

To try it: `LANGUAGE=xx python3 -m plaython`, or choose it in **View → Language** and open Plaython again.
