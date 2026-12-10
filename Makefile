PYTHON := .venv/bin/python

.PHONY: venv install demo data-sufosat data-bd-foret data landes pilote site clean

venv:
	python3 -m venv .venv
	$(PYTHON) -m pip install --upgrade pip

install: venv
	$(PYTHON) -m pip install -r requirements.txt

demo: install
	$(PYTHON) scripts/run_demo.py

data-sufosat: install
	$(PYTHON) scripts/telecharger_sufosat.py

data-bd-foret: install
	$(PYTHON) scripts/telecharger_bd_foret.py --departement 40

data: data-sufosat data-bd-foret

landes: install
	$(PYTHON) scripts/run_region.py --bbox 280000 6270000 420000 6490000 \
		--source sufosat --sortie outputs/landes-sufosat

pilote: install
	$(PYTHON) scripts/run_region.py --bbox 330000 6310000 390000 6370000 \
		--source sufosat --sortie outputs/landes-pilote

site: install
	$(PYTHON) scripts/exporter_site.py

clean:
	rm -rf outputs/* .venv
