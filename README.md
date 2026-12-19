# Article CLI

[![CI](https://github.com/feelpp/article.cli/actions/workflows/ci.yml/badge.svg)](https://github.com/feelpp/article.cli/actions/workflows/ci.yml)
[![PyPI version](https://badge.fury.io/py/article-cli.svg)](https://badge.fury.io/py/article-cli)
[![Python Support](https://img.shields.io/pypi/pyversions/article-cli.svg)](https://pypi.org/project/article-cli/)

A command-line tool for managing LaTeX and Typst documents with git integration and Zotero bibliography synchronization.

## Features

- **Repository Initialization**: Complete setup for LaTeX or Typst projects with one command
- **Project Types**: Support for articles, Beamer presentations, posters, and Typst documents
- **LaTeX Compilation**: Compile documents with latexmk/pdflatex/xelatex/lualatex, watch mode, shell escape support
- **Typst Compilation**: Full support for Typst documents with watch mode and custom font paths
- **Font Installation**: Download and install fonts for XeLaTeX projects (Marianne, Roboto Mono, etc.)
- **GitHub Actions Workflows**: Automated PDF compilation with XeLaTeX support, artifact upload, and GitHub releases
- **Git Release Management**: Create, list, and delete releases with gitinfo2 support
- **Zotero Integration**: Synchronize bibliography from Zotero with robust pagination and error handling
- **Lifecycle Commands**: Use `init`, `setup`, `doctor`, `bib update`, `compile`, `version`, and `release`
- **LaTeX Build Management**: Clean build files and manage LaTeX compilation artifacts
- **Git Hooks Setup**: Automated setup of git hooks for gitinfo2 integration
- **Repository Diagnostics**: `doctor` checks for git, hooks, build tools, Zotero, workflows, release readiness, and safe repairs with `--fix`
- **Project Configuration**: Auto-generates pyproject.toml with article-cli settings
- **Documentation**: Creates project README files and ships an Antora documentation site

## Installation

### From PyPI (recommended)

```bash
uv tool install article-cli
```

### From Source

```bash
git clone https://github.com/feelpp/article.cli.git
cd article.cli
uv sync --all-extras --dev
uv run article-cli --help
```

### Development Commands

```bash
uv sync --all-extras --dev
uv run pytest
uv run black --check src tests
uv run mypy src
uv build
```

### Documentation Site

The documentation site is built with Antora and the Feel++ Antora UI bundle:

```bash
npm install
npm run docs:build
npm run docs:preview
```

The generated site is written to `build/site`.

## Quick Start

### For New Projects

1. **Initialize your LaTeX article repository**:
   ```bash
   cd your-article-repo
   article-cli init --title "Your Article Title" --authors "Author One,Author Two"
   ```

   This creates:
   - `.github/workflows/latex.yml` - Complete CI/CD pipeline
   - `pyproject.toml` - Project configuration with article-cli settings
   - `README.md` - Documentation and usage instructions
   - `.gitignore` - LaTeX-specific ignore rules
   - `.vscode/settings.json` - LaTeX Workshop configuration
   - `.vscode/ltex.dictionary.en-US.txt` - Custom dictionary

2. **Configure Zotero** (add as GitHub secret):
   ```bash
   export ZOTERO_API_KEY="your_api_key_here"
   ```

3. **Setup git hooks and update bibliography**:
   ```bash
   article-cli doctor
   article-cli doctor --fix
   article-cli setup --dry-run
   article-cli setup
   article-cli bib update --dry-run
   article-cli bib update
   ```

4. **Commit and push** to trigger automated PDF compilation!

### For Existing Projects

1. **Setup git hooks** (run once per repository):
   ```bash
   article-cli doctor
   article-cli doctor --fix
   article-cli setup
   ```

2. **Configure Zotero credentials**:
   ```bash
   export ZOTERO_API_KEY="your_api_key_here"
   export ZOTERO_GROUP_ID="your_group_id"  # or ZOTERO_USER_ID
   ```

3. **Update bibliography from Zotero**:
   ```bash
   article-cli bib update
   ```

4. **Compile, refresh version metadata, and create a release**:
   ```bash
   article-cli compile
   article-cli version
   article-cli release v1.0.0 --dry-run
   article-cli release v1.0.0
   ```

## Configuration

### Environment Variables

- `ZOTERO_API_KEY`: Required for BibTeX updates. CSL group reads try anonymous access first.
- `ZOTERO_USER_ID`: Your Zotero user ID (alternative to group ID)
- `ZOTERO_GROUP_ID`: Your Zotero group ID (alternative to user ID)

### Local Configuration File

Create a `.article-cli.toml` file in your project root for project-specific settings:

```toml
[zotero]
api_key = "your_api_key_here"
group_id = "4678293"  # Default for article.template
# user_id = "your_user_id"  # alternative to group_id
output_file = "references.bib"

[git]
auto_push = false
default_branch = "main"

[workflow]
runner_policy = "github"
github_runner = "ubuntu-24.04"
self_hosted_label = "self-texlive"
self_hosted_org = ""
bibliography = "off"
release = "github"
artifact_includes = []

[latex]
clean_extensions = [".aux", ".bbl", ".blg", ".log", ".out", ".synctex.gz"]

[fonts]
directory = "fonts"

[fonts.sources]
marianne = "https://github.com/ArnaudBelcworking/Marianne/archive/refs/heads/master.zip"
roboto-mono = "https://github.com/googlefonts/RobotoMono/releases/download/v3.000/RobotoMono-v3.000.zip"

[themes]
directory = "."

# Custom theme sources (numpex is built-in)
# [themes.sources.my-theme]
# url = "https://example.com/theme.zip"
# description = "My custom theme"
# files = ["beamerthememytheme.sty"]
# typst_files = ["mytheme.typ"]
# requires_fonts = false
# engine = "pdflatex"

[typst]
font_paths = ["fonts/", "~/.fonts/"]
build_dir = "build"
```

## Usage

### Repository Initialization

```bash
# Initialize a new article repository (auto-detects main .tex file)
article-cli init --title "My Article Title" --authors "John Doe,Jane Smith"

# Initialize a Beamer presentation project
article-cli init --title "My Presentation" --authors "Author" --type presentation

# Initialize with numpex theme (requires theme files from presentation.template.d)
article-cli init --title "NumPEx Talk" --authors "Author" --type presentation --theme numpex

# Initialize a Typst presentation project
article-cli init --title "My Typst Talk" --authors "Author" --type typst-presentation

# Initialize a Typst poster project
article-cli init --title "My Typst Poster" --authors "Author" --type typst-poster

# Specify custom Zotero group ID
article-cli init --title "My Article" --authors "Author" --group-id 1234567

# Specify main .tex file explicitly
article-cli init --title "My Article" --authors "Author" --tex-file article.tex

# Force overwrite existing files
article-cli init --title "My Article" --authors "Author" --force

# Generate CI that checks Zotero bibliography freshness
article-cli init --title "My Article" --authors "Author" --ci-bib check

# Generate CI with opt-in self-hosted runner discovery
article-cli init --title "My Article" --authors "Author" \
  --ci-runner-policy self-hosted-auto --ci-self-hosted-org my-org
```

The `init` command sets up:
- **GitHub Actions workflow** for automated PDF compilation and releases (with XeLaTeX support for presentations)
- **pyproject.toml** with dependencies and article-cli configuration
- **README.md** with comprehensive documentation
- **.gitignore** with LaTeX-specific patterns
- **VS Code configuration** for LaTeX Workshop with auto-build and SyncTeX
- **Font configuration** (for presentation projects using custom themes)

### Git Release Management

```bash
# Refresh paper version metadata (LaTeX or Typst)
article-cli version

# Refresh metadata, compile, and check the PDF version text
article-cli version --compile --check-pdf

# Preview a new release tag
article-cli release v1 --dry-run

# Create a checked local release tag
article-cli release v1

# Check bibliography freshness during release, then push the tag
article-cli release v1 --bib check --push

# List recent releases
article-cli list --count 10

# Delete a release
article-cli delete v1.2.3

# Deprecated alias retained for compatibility
article-cli create v1.2.3
```

### Bibliography Management

```bash
# Preview bibliography update
article-cli bib update --dry-run

# Update bibliography from Zotero
article-cli bib update

# Specify custom output file
article-cli bib update --output my-refs.bib

# Skip backup creation
article-cli bib update --no-backup

# Deprecated alias retained for compatibility
article-cli update-bibtex
```

#### Offline bibliographies for Antora

BibTeX remains the default. Start with a local CSL JSON array in `export.json`.
For a minimal example, save this array as `export.json` in an empty directory.

```json
[{"id":"cahn1961","type":"article-journal","title":"On spinodal decomposition","DOI":"10.1016/0001-6160(61)90182-1"}]
```

Each entry needs a title, a CSL type and an ID. Use an editorial ID or a
Zotero group item URI. For numeric IDs, supply a stable `citation-key`.
Review the metadata before committing the snapshot.

```bash
out=toolboxes/modules/ROOT/partials/references.csl.json
keys=toolboxes/references.lock.json
article-cli bib update --format csl-json --from-csl export.json --output "$out" --lock "$keys"
article-cli bib update --format csl-json --check --output "$out" --lock "$keys"
```

The first command creates the snapshot and registers `local:cahn1961` as
`cahn1961`. The second checks canonical bytes and registered keys offline.
With a source, `--check` compares against that source without writing
(exit 1 for differences or errors). `--dry-run` only checks the plan.
Keep both files in version control. Only cite the public ID in AsciiDoc,
for example `cite:cahn1961[]`, with one `references::[]` block per citing page.
Use [the Feel++ citations extension](https://github.com/feelpp/feelpp-asciidoctor-extensions/releases/tag/v1.2.0)
to render references. The [site-wide cited works index](https://github.com/feelpp/feelpp-antora-extensions/releases/tag/v1.2.0)
is optional. Site builds never run a refresh.

To refresh from a group, select a root by key. For example, try the public
DG collection in a separate directory.

```bash
article-cli bib update --format csl-json --group-id 4678293 --collection EENQSASP \
  --recursive --output dg.csl.json --lock dg.lock.json
```

Alternatively use `--collection-path toolbox/cfpdes/cahn-hilliard` once the
hierarchy exists. Each segment must match one child exactly. Use a collection
key for names containing slashes or to survive renames. Recursive reads include
the root. The first ID comes from the citation key or `z` plus the item key.
IDs start with an ASCII letter followed by letters, digits, dots, underscores
or hyphens. To migrate a local ID, replace its `local:cahn1961` registry key
with the verified `groups/4678293/items/XXXXXXXX` identity, keeping the value.
Review removals and resolve duplicate IDs or normalized DOIs before syncing.
Use public HTTPS links without credentials, queries or fragments. The exporter
prefers a DOI and omits notes, attachments, annotations and private fields.
Use plain DOIs or a single layer of URL encoding. Malformed escapes and
residual percent signs in DOIs fail validation. A failed validation leaves
both files unchanged. Each file is replaced atomically, starting with the
registry. If the second replacement fails, rerun the update to finish it.

### LaTeX Compilation

```bash
# Compile with latexmk (default engine)
article-cli compile

# Compile specific file with latexmk
article-cli compile main.tex

# Compile with pdflatex engine
article-cli compile --engine pdflatex

# Compile with XeLaTeX (for custom fonts)
article-cli compile --engine xelatex

# Compile with LuaLaTeX
article-cli compile --engine lualatex

# Enable shell escape (for code highlighting, etc.)
article-cli compile --shell-escape

# Watch for changes and auto-recompile
article-cli compile --watch

# Clean before and after compilation
article-cli compile --clean-first --clean-after

# Specify output directory
article-cli compile --output-dir build/
```

### Paper Version Metadata

`article-cli version` writes LaTeX's `gitHeadLocal.gin` for `gitinfo2`, or a
portable `gitHeadLocal.json` snapshot beside a Typst main document. The Typst
snapshot contains the commit, short hash, branch, description, nearest tag,
commit date, and dirty flag. Generated metadata is excluded from dirty detection;
tracked source changes count as dirty, matching the existing LaTeX behavior.
`--dry-run` reports planned changes without writing files.

```latex
\usepackage[local]{gitinfo2}
% In the document body:
Version: \gitDescribe{} / \gitAbbrevHash{}
```

```typst
#let git = json("gitHeadLocal.json")
#set page(footer: align(center)[Version: #git.description])
```

New built-in templates include a version stamp. Typst compilation refreshes its
snapshot when Git is available; extracted source archives keep their frozen
snapshot. Typst reads JSON directly, so no extra Typst package is needed.

```bash
article-cli version --document main.typ --compile --check-pdf --checksum
article-cli version --document main.tex --compile --check-pdf
```

### Submission Source Bundles (LaTeX and Typst)

```bash
# Build and package the main document and its recorded dependencies
article-cli bundle main.tex --verify
article-cli bundle main.typ --verify

# Preview an existing build without changing any files
article-cli bundle main.tex --dry-run

# Extend project policy for one archive
article-cli bundle main.tex --include 'supplement/**' --exclude 'reviews/**' -o dist/preprint.zip
```

`bundle` automatically selects a LaTeX or Typst backend. LaTeX uses `latexmk`
and TeX recorder data; Typst 0.14+ uses native JSON dependency reporting, including
dynamically loaded data, imports, figures, and bibliography styles. The command
writes a reproducible ZIP and an adjacent JSON manifest with file hashes.
`--verify` recompiles only the selected files in a temporary directory before
publishing the archive. Both formats share the same selection and output policy.

```toml
[tool.article-cli.bundle]
output = "dist/preprint.zip"
include = ["supplement/**"]
exclude = ["reviews/**", "local-only/**"]
include_pdf = false
verify = true
```

Paths and globs are relative to the main document's directory, which becomes the
ZIP root. Include patterns add files to detected dependencies; CLI patterns extend
those in configuration. Exclusions take precedence, and excluding a required
source fails with an explanation. `**` matches any number of directories.

Git repository internals, virtual environments, `local-only`, `.env` files, and build logs are
excluded by default. The main PDF is excluded unless `--include-pdf` is set; figure
PDFs remain included. Keep all local dependencies and the build directory under
the main document's directory. System TeX packages are supplied by the receiving
service. LaTeX shell escape is disabled.

Typst imports from external versioned packages are copied, with their manifests
and license files, under `.article-cli/typst-packages`. Configured local
`[tool.article-cli.typst].font_paths` must be under the document directory; font
files are included and their relative search paths recorded in the manifest.
System fonts remain environment dependencies. To compile an extracted Typst bundle:

```bash
typst compile --root . --package-path .article-cli/typst-packages main.typ
# Add --font-path fonts when the bundle uses a configured local font directory.
```

Use `--build-dir build --no-build` to reuse existing LaTeX `.fls`/`.aux`/`.bbl`
data or Typst `<document>.typst-deps.json` metadata, or `--force` to replace an
existing ZIP and manifest. Typst dependency metadata is generated by `bundle`;
a previous plain `compile` does not create it. Dry runs require existing metadata. `--no-verify` and `--no-include-pdf` override project policy.
Verification checks local compilability; HAL/arXiv still apply their own submission
and supported-format requirements. This command prepares files without uploading them.

Run `article-cli version` before bundling when you need an up-to-date provenance
stamp. Bundling preserves the selected snapshot during compilation and verification.

### Typst Compilation

```bash
# Compile a Typst document (auto-detects .typ files)
article-cli compile presentation.typ

# Compile with explicit Typst engine
article-cli compile --engine typst document.typ

# Watch for changes and auto-recompile
article-cli compile presentation.typ --watch

# Specify custom font paths
article-cli compile presentation.typ --font-path fonts/

# Multiple font paths
article-cli compile presentation.typ --font-path fonts/ --font-path ~/.fonts/

# Specify output directory
article-cli compile presentation.typ --output-dir build/
```

**Note:** The engine is automatically detected from the file extension:
- `.tex` files use LaTeX engines (latexmk by default)
- `.typ` files use the Typst engine

### Font Installation

Install fonts for XeLaTeX projects (useful for custom Beamer themes):

```bash
# Install default fonts (Marianne, Roboto Mono) to fonts/ directory
article-cli install-fonts

# Install to a custom directory
article-cli install-fonts --dir custom-fonts/

# Force re-download even if fonts exist
article-cli install-fonts --force

# List installed fonts
article-cli install-fonts --list
```

**Default fonts:**
- **Marianne**: French government official font
- **Roboto Mono**: Google's monospace font for code

### Theme Installation

Install Beamer themes for presentations:

```bash
# List available themes
article-cli install-theme --list

# Install numpex theme (NumPEx Beamer theme)
article-cli install-theme numpex

# Install to a custom directory
article-cli install-theme numpex --dir themes/

# Force re-download even if theme exists
article-cli install-theme numpex --force

# Install from a custom URL
article-cli install-theme my-theme --url https://example.com/theme.zip
```

**Available themes:**
- **numpex**: NumPEx theme following French government visual identity
  - LaTeX: Beamer theme files (requires XeLaTeX and custom fonts)
  - Typst: `numpex.typ` theme file for Typst presentations

**Complete LaTeX presentation setup:**
```bash
# 1. Install the theme
article-cli install-theme numpex

# 2. Install required fonts
article-cli install-fonts

# 3. Compile with XeLaTeX
article-cli compile presentation.tex --engine xelatex
```

**Complete Typst presentation setup:**
```bash
# 1. Install the theme (includes numpex.typ)
article-cli install-theme numpex

# 2. Compile with Typst
article-cli compile presentation.typ --font-path fonts/
```

### Project Setup

```bash
# Diagnose repository readiness without modifying files
article-cli doctor

# Emit machine-readable diagnostics for CI
article-cli doctor --json

# Apply safe repairs for hooks, output directories, and gitHeadLocal.gin
article-cli doctor --fix

# Setup git hooks for gitinfo2
article-cli setup

# Clean LaTeX build files
article-cli clean
```

### Advanced Usage

```bash
# Override configuration via command line
article-cli bib update --api-key YOUR_KEY --group-id YOUR_GROUP

# Specify custom configuration file
article-cli --config custom-config.toml bib update
```

## Release Tags

The default paper release policy accepts short and full version tags:
- `vX` for paper milestones (e.g., `v1`)
- `vX.Y` or `vX.Y.Z` for more detailed paper releases
- `vX.Y.Z-rc.N`, `vX.Y.Z-beta.N`, or similar pre-release suffixes

Use `[tool.article-cli.release] tag_policy = "semver"` when a repository must require strict `vX.Y.Z` semantic-version tags. The release command does not commit, force-retag, push, or create a GitHub release unless the corresponding explicit flag is passed.

## Requirements

- Python 3.11+
- Git repository with gitinfo2 package (for LaTeX integration)
- Zotero account with API access for BibTeX updates or private collections
- Typst CLI (for Typst compilation) - install from https://typst.app/
- Node.js 20+ for building the Antora documentation site

## License

MIT License - see LICENSE file for details.

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## Changelog

### v2.2.0
- Import CSL JSON or synchronize a Zotero collection tree for Antora
- Keep stable citation keys and check the bibliography offline with `bib update --format csl-json --check`
- Continue using BibTeX by default

### v2.1.0
- Require Python 3.11+ and use its built-in TOML parser
- Add LaTeX and Typst submission bundles and portable paper version metadata

### v2.0.1
- Keep Python package, generated-template minimum version, Antora component version, docs package version, and lockfiles synchronized
- Add a release-version bump script and CI test to prevent stale documentation version labels

### v2.0.0
- Treat the paper lifecycle as explicit commands: `init`, `setup`, `doctor`, `bib update`, `compile`, `version`, and `release`
- Add safe `doctor --fix` repairs for output directories, managed git hooks, and `gitHeadLocal.gin`
- Make `release` the checked paper release workflow and keep `create` as a deprecated compatibility alias
- Drop Python 3.8 support; test Python 3.9 through 3.13
- Move generated templates and workflows to package Jinja2 resources
- Add Antora documentation with Feel++ Antora UI

### v1.5.0
- Add `doctor` diagnostics with JSON output and safe `--fix` repairs
- Split CLI implementation into command modules
- Make setup hooks more robust and worktree-safe
- Standardize development and CI workflows on `uv`
- Add an Antora documentation site using the Feel++ Antora UI

### v1.4.0
- Add full Typst document compilation support
- New `TypstCompiler` class for Typst documents
- Auto-detection of `.typ` files with automatic engine selection
- Watch mode for Typst with live recompilation
- Custom font path support (`--font-path` option)
- New project types: `typst-presentation` and `typst-poster`
- Theme installation now includes Typst files (e.g., `numpex.typ`)
- Typst configuration section in config files

### v1.3.0
- Add theme installation command (`install-theme`) for Beamer presentations
- Built-in support for numpex theme with automatic download
- Extended GitHub Actions workflow with XeLaTeX and multi-document support

### v1.2.0
- Add font installation command (`install-fonts`) for XeLaTeX projects
- Support Marianne and Roboto Mono fonts by default
- Add presentation project type with Beamer template support
- Add `--engine` option for xelatex and lualatex compilation
- Improved CI/CD with font installation steps

### v1.1.0
- Add `init` command for repository initialization
- Add `compile` command with watch mode and multiple engines
- GitHub Actions workflow generation
- VS Code configuration generation

### v1.0.0
- Initial release
- Git release management
- Zotero bibliography synchronization
- LaTeX build file cleanup
- Configuration file support
