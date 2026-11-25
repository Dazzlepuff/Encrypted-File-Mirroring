# Recording the presentation

Presented by Owen Chilson. Project team: Owen Chilson and Artyom Megega.

Open `CSCI312_Encrypted_File_Mirroring.pptx` in PowerPoint. All 12 slides have
complete spoken narration in their speaker notes. The same script is in
`Speaker_Notes.txt`. Rehearse the presentation to keep the recording within
the required 15–20 minutes. Speaking pace and pauses affect its length.

Slide 10 contains the observed two-machine update results and matching
version-two hash. It summarizes terminal output; it is not a terminal
screenshot. `Slide_Overview.png` and `previews/` provide visual previews.

The blockchain rubric in `19.pdf`, page 19, requires a recorded PowerPoint
presentation and a separate short video showing continuous synchronization.
It does not specify a facecam. Record your voice with the slides, and record
the running terminals for the separate demo. Follow any additional D2L
instructions from the instructor.

## Open on another computer

Pull the latest `main` branch, or clone the repository. Open the PowerPoint
file inside this folder; no Python or Node setup is needed to open or record
the existing deck. Use PowerPoint's recording view to read the speaker notes
while recording the slideshow and narration. Check that the exported video
plays correctly and contains your microphone audio.

The completed recordings still need to be submitted in D2L with the source
and documentation. Committing the deck to GitHub does not submit the project.

## Rebuild the editable deck

Only needed when changing the generated presentation:

```powershell
cd presentation
npm.cmd ci
npm.cmd run build
```

Edit `narration.js` for the spoken script and `build_presentation.js` for the
slide content and layout. References are in `Presentation_References.txt`.
The build also regenerates the preview images and script text.

Keep keys, bearer tokens, virtual environments, demo files, and recordings
outside the committed presentation assets. The SSH login key and MIRROR's
RSA transfer key are separate credentials.
