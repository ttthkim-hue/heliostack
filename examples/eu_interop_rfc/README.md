# European Open-Energy Interoperability RFC — Minimal Working Examples (MWEs)

These three self-contained, zero-network scripts demonstrate the draft Phase 1 interoperability interfaces for **`PyPSA`**, **`oemof.solph` / `oemof-datapackage`**, and **`pvlib` + `RO-Crate 1.1` provenance** using HelioStack's bundled `CC BY 4.0` European negative-price fixture (`fixtures/market/eu_negative_price_20240512_ccby4.json`, Bundesnetzagentur SMARD / Fraunhofer ISE Energy-Charts).

All three scripts run offline with the Python standard library (zero external API calls and no heavy optional solver installs required to inspect the schema):

```bash
python examples/eu_interop_rfc/mwe_pypsa_adapter_schema.py
python examples/eu_interop_rfc/mwe_oemof_datapackage_schema.py
python examples/eu_interop_rfc/mwe_pvlib_rocrate_provenance.py
```

Feedback on missing constraint fields, column naming, or `RO-Crate 1.1` metadata conventions is welcome in the repository Issues and Discussions.
