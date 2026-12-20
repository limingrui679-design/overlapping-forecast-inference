PYTHON ?= python
.PHONY: verify reproduce analyze
verify:
	$(PYTHON) -m operator_clocks.zone_decisions --check
	$(PYTHON) -m transfer.alignment --check
	$(PYTHON) -m gb_clock.replay --check
	$(PYTHON) -m gb_clock.decision --check
	$(PYTHON) -m gb_clock.panel --check
	$(PYTHON) -m operator_clocks.replay --check
	$(PYTHON) -m operator_clocks.panel --check
	$(PYTHON) -m nyiso.replay --check
	$(PYTHON) -m nyiso.revision --check
	$(PYTHON) vintage/replay.py --check
	$(PYTHON) vintage/sequence.py --check
	$(PYTHON) -m unittest discover -s tests
	$(PYTHON) -m tools.check
	$(PYTHON) -m overlapci.cli results/example.csv --width 7 --rho 0.745 --draws 99
reproduce:
	$(PYTHON) -m tools.reproduce
analyze:
	$(PYTHON) -m tools.study
	$(PYTHON) -m tools.calendar_check
	$(PYTHON) -m tools.plot
