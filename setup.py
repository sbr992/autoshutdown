from setuptools import setup

setup(
    name="AutoShutdown",
    version="2.4",
    description="Countdown and power actions for Deluge 2.2 (GTK3)",
    url="https://github.com/sbr992/autoshutdown",
    author="Calum Lind and Ray Chen (original plugin), sbr992 (Deluge 2.2 port)",
    license="GPL-3.0-or-later",
    license_files=["LICENSE"],
    packages=["autoshutdown"],
    zip_safe=True,
    entry_points={
        "deluge.plugin.core": ["AutoShutdown = autoshutdown:CorePlugin"],
        "deluge.plugin.gtk3ui": ["AutoShutdown = autoshutdown:Gtk3UIPlugin"],
    },
)
