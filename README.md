# christmas - how many sleeps
## Browser regression tests

GitHub Actions runs the Playwright suite on pushes and pull requests. The tests
load the local HTML in Chromium, block external requests and simulate local
midnights from 17 December through 7 January. No server or clock changes needed.

From the repository root with Python 3.12 in a virtual environment, run

```sh
python -m pip install -r _tests/requirements.txt
python -m playwright install chromium
python -m unittest discover -s _tests -v
```

On Linux, use `python -m playwright install --with-deps chromium` if system
libraries are missing. To use an existing Chromium instead, skip the browser
install and set `CHROMIUM_PATH` to its executable path.
