# Run the Toolbox

The [quick start](Quick%20Start.md) covers starting the program and using the bundled app list.

- Windows or macOS standalone builds include Python. Use the artifact matching your OS and version from [GitHub Actions](https://github.com/waliworld/ID6_installer/actions/workflows/release.yml).
- For the portable download, extract the complete ZIP. With Python 3.11 or newer installed, open `Start Toolbox (Windows).bat` or `Start Toolbox (Mac).command`. You can also run `python app.py` in the extracted directory.
- The Toolbox opens a local web page and needs OpenSSH for authorized vehicle connections. The included apps list works offline.

To make your own build, see the [integration guide](docs/INTEGRATION.md). Keep the application and all bundled components noncommercial.
