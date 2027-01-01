# Instala Plaython como programa del sistema. Lo usan los paquetes; para tu usuario está ./install.sh
#   make install PREFIX=/usr DESTDIR=carpeta CANAL=apt [VENDOR=vendor]
# CANAL dice cómo se instaló (apt, arch...) y VENDOR, de dónde copiar lo que va incluido.
PREFIX ?= /usr/local
DESTDIR ?=
CANAL ?= fuente
VENDOR ?=
LIB = $(DESTDIR)$(PREFIX)/lib/plaython
SHARE = $(DESTDIR)$(PREFIX)/share

# Sin argumentos no hace nada: no hay que compilar
all:

install:
	install -d $(LIB)/plaython/idiomas $(DESTDIR)$(PREFIX)/bin
	install -m 644 plaython/*.py plaython/plaython.svg $(LIB)/plaython/
	install -m 644 plaython/idiomas/*.po $(LIB)/plaython/idiomas/
	echo $(CANAL) > $(LIB)/plaython/canal
	if [ -n "$(VENDOR)" ]; then cp -r "$(VENDOR)" $(LIB)/vendor; fi
	sed 's|@LIB@|$(PREFIX)/lib/plaython|g' empaquetado/plaython > $(DESTDIR)$(PREFIX)/bin/plaython
	chmod 755 $(DESTDIR)$(PREFIX)/bin/plaython
	install -D -m 644 plaython.desktop $(SHARE)/applications/plaython.desktop
	install -D -m 644 plaython/plaython.svg $(SHARE)/icons/hicolor/scalable/apps/plaython.svg
	install -D -m 644 empaquetado/plaython.metainfo.xml $(SHARE)/metainfo/plaython.metainfo.xml

.PHONY: all install
