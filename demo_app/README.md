# ShopFast — Bug2PR Demo App

A tiny Flask app with **five staged bugs** for demoing Bug2PR end-to-end.

## Quick start

```bash
pip install flask
python demo_app/shopfast.py
```

App runs on http://127.0.0.1:5050

## Trigger a bug, paste into Bug2PR

| Route                  | Bug                                  | Error class       |
|------------------------|--------------------------------------|-------------------|
| `GET /user/99`         | Unknown user → `.username` on None   | `AttributeError`  |
| `GET /price/0`         | Divide by `count=0`                  | `ZeroDivisionError` |
| `GET /coupon`          | Order has no `'coupon'` key          | `KeyError`        |
| `GET /items/5`         | Index empty `items` list             | `IndexError`      |
| `GET /search`          | Missing `?q=` query param            | `AttributeError`  |

When any of these fail, the **full traceback** is printed to the terminal
between `===` banners — perfect for copy/paste straight into the
**War Room** at http://localhost:5173/war-room.
