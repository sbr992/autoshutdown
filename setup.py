from setuptools import setup
setup(name='AutoShutdown',version='2.2.1',packages=['autoshutdown'],zip_safe=True,
      description='Power actions after Deluge downloads finish (GTK3)',
      author='Calum Lind and Ray Chen (original plugin), community port',
      license='GPL-3.0-or-later',license_files=['LICENSE'],
      entry_points={'deluge.plugin.core':['AutoShutdown = autoshutdown:CorePlugin'],
                    'deluge.plugin.gtk3ui':['AutoShutdown = autoshutdown:Gtk3UIPlugin']})
