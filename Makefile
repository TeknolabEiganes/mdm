default: pull update

.PHONY: pull
pull:
	@git pull

.PHONY: update
update: pull
	@python setup.py --update --restore

.PHONY: upgrade
upgrade: pull
	@python setup.py --upgrade --install --restore

.PHONY: install
install: pull
	@python setup.py --install --restore

.PHONY: restore
restore: pull
	@python setup.py --restore

.PHONY: check
check:
	@python setup.py --check

.PHONY: enroll
enroll:
	@python setup.py --enroll

.PHONY: help
help:
	@echo "usage: teknolab [install] [check] [update] [upgrade] [restore] [enroll] [pull]"
	@echo
	@echo "options:"
	@echo "  restore, -r   Restore environment"
	@echo "  install, -i   Install packages"
	@echo "  check         Check installed packages against the baseline"
	@echo "  update, -u    Update packages"
	@echo "  upgrade, -U   Upgrade everything"
	@echo "  enroll, -e    Enroll device in TeknoLab"
	@echo "  pull, -p      Pull latest changes"
