# Access
- Data: `danishenterprise.danishenterprise`, four metric views and one carrier name table (see `bindings/`).
- The app's service principal has `SELECT` on those views only, not on the tables.
- Everyone who can open the app sees the same rows.
- Who may open the app: TO_SET (group name). How to ask: TO_SET (contact).
