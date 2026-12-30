"""Putting the kit into a Kioku IPA: ../../patch_ipa.py goes through the steps, each in a module here.

    archive     the IPA as a folder and back
    points      every place in Kioku and Anki that the kit leans on, and whether it is still there
    hooks       the kit's calls in Kioku's start; the compiled protobuf
    infoplist   build number, icons, file types, frame rate
    launchscreen  iOS's first picture of the app, in black
    kit         the kit's version and syntax; the add-on that goes with it
    bytecode    compiled Python for the whole app

Python 3.9 is enough, so that a Mac's own python3 can do it.
"""
