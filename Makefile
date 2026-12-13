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

.PHONY: lock
lock:
	@python setup.py --lock

.PHONY: snapshot
snapshot:
	@python tools/snapshot.py capture

.PHONY: publish-snapshot
publish-snapshot:
	@test -n "$(TAG)" || (echo "Usage: make publish-snapshot TAG=baseline-YYYYMMDD" && exit 1)
	@python tools/snapshot.py publish dist/teknolab-baseline.tar.gz --tag "$(TAG)"

.PHONY: deploy-snapshot
deploy-snapshot:
	@test -n "$(TAG)" || (echo "Usage: make deploy-snapshot TAG=baseline-YYYYMMDD [APPLY=1]" && exit 1)
	@python tools/deploy_snapshot.py "$(TAG)" $(if $(APPLY),--apply)

.PHONY: enroll
enroll:
	@python setup.py --enroll

.PHONY: help
help:
	@echo "usage: teknolab [install] [check] [lock] [snapshot] [publish-snapshot TAG=...] [deploy-snapshot TAG=... [APPLY=1]] [update] [upgrade] [restore] [enroll] [pull]"
	@echo
	@echo "options:"
	@echo "  restore, -r   Restore environment"
	@echo "  install, -i   Install packages"
	@echo "  check         Check installed packages against the baseline"
	@echo "  lock          Capture versions from this machine as the approved baseline"
	@echo "  snapshot      Bundle retained package artifacts from this machine"
	@echo "  publish-snapshot TAG=... Upload the bundle as a GitHub Release"
	@echo "  deploy-snapshot TAG=... Verify/plan a release; add APPLY=1 to install"
	@echo "  update, -u    Update packages"
	@echo "  upgrade, -U   Upgrade everything"
	@echo "  enroll, -e    Enroll device in TeknoLab"
	@echo "  pull, -p      Pull latest changes"
