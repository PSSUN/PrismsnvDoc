project = "PrismSNV"
author = "PrismSNV Team"
release = "0.1.0"
language = "en"

extensions = [
    "myst_parser",
    "sphinx_design",
    "sphinx_copybutton",
    "sphinx.ext.autosectionlabel",
    "sphinx.ext.githubpages",
]

myst_enable_extensions = [
    "colon_fence",
    "deflist",
    "fieldlist",
    "substitution",
]

source_suffix = {
    ".rst": "restructuredtext",
    ".md": "markdown",
}

templates_path = ["_templates"]
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store"]

html_theme = "shibuya"
html_title = "PrismSNV User Documentation"
html_favicon = "_static/logo-icon.png"
html_static_path = ["_static"]
html_css_files = ["custom.css"]

html_theme_options = {
    "accent_color": "indigo",
    "dark_code": True,
    "light_logo": "_static/logo-icon.png",
    "dark_logo": "_static/logo-icon-dark.png",
    "github_url": "https://github.com/xjtu-omics/PrismSNV",
    "nav_links": [
        {"title": "Quick Start", "url": "getting-started"},
        {"title": "FAQ", "url": "outputs-and-faq"},
    ],
}

# Avoid duplicate section label warnings across pages
autosectionlabel_prefix_document = True
