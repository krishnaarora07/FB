# Animated football Shorts

This workflow runs daily at 18:30 IST after it is merged into the default branch.
Run it manually from Actions to review an MP4 artifact. The scheduled workflow
publishes when the repository variable ANIMATED_SHORTS_PUBLISH is set to true.
A manual run from main can also publish using the publish checkbox. Both use
the existing YouTube OAuth token secret and uploader.

The queue starts with The Penalty Pass. Add an episode JSON in queue/ and a
renderer that accepts one argument, the output MP4 path. Queue filenames
determine order and must be unique and stable. The runner selects one episode
per run, generates the video and verifies the picture and audio before upload.
Scripts and staging for additional stories still need to be authored.

A pending upload record means YouTube may have accepted the upload before the
workflow recorded its ID. Check YouTube Studio for that episode before
resolving the record in upload_state.json. Mark it published with the video ID
if it exists, or remove the pending record if you confirm the upload failed.
