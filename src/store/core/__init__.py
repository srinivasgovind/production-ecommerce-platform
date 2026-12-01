"""App-agnostic building blocks: database, logging, health, middleware, errors.

Rule: core/ never imports from features (catalog/, ...) or from store.config.
Callers pass in plain values, so this package works the same in any project.
"""
