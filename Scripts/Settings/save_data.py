"""Save recovery preferences, and moving saves to another computer."""

BACKUP_COUNT = {
    "name": "Automatic backups to keep",
    "attr": "backup_count",
    "type": "slider",
    "display": "number",
    "min": 0,
    "max": 25,
    "step": 1,
    "default": 3,
    "description": "How many automatic backups do you want to keep? KEEP IN MIND: reducing this number WILL delete any older backups beyond the new limit!",
    "suffix": "",
    "accepted": "0-25",
}

SETTINGS = [
    {
        "name": "Backups",
        "attr": "browse_backups",
        "type": "action",
        "default": "",
        "persistent": False,
        "description": "Create, restore, and delete backups, recover deleted profiles, and set automatic backup retention.",
        "accepted": ["Enter", "Click"],
    },
    {
        "name": "Export save",
        "attr": "export_save",
        "type": "action",
        "default": "",
        "persistent": False,
        "description": "Puts all your saves and settings into one .bench file. Import it on another computer, or on the website, to go on playing there.",
        "accepted": ["Enter", "Click"],
    },
    {
        "name": "Import save",
        "attr": "import_save",
        "type": "action",
        "default": "",
        "persistent": False,
        "description": "Replaces all saves and settings with the ones from a .bench file. The file is checked first, and your current saves are kept in a safety copy.",
        "accepted": ["Enter", "Click"],
    },
    {
        "name": "Reset all settings",
        "attr": "reset_settings",
        "type": "action",
        "default": "",
        "persistent": False,
        "description": "Restore default preferences and key bindings.",
        "accepted": ["Enter", "Click"],
    },
]
