"""Catalog feature: browsing products and their variants.

Layers (calls only go down): endpoints → service → domain ← repository.
Other features use this one only through its service, never its repository or tables.
"""
