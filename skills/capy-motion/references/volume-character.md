# A character in volume: one skin, modelled, rigged, made to act

For a film in volume (`explain.md`) that needs someone on screen: a child who asks the question, a guide, a mascot. Shapes glued together (a ball for the head, tubes for the arms, a sausage for the mouth) are seen at once and judged sloppy; this method makes a character that holds up in close-up. It needs Blender (4.2 or later; tested on 5.1) and its own Python, which ships numpy and `openvdb`.

The working example is in `assets/volume/`: a boy in a striped t-shirt who waves, counts two fingers, puts a hand on his heart and pulls a face of disgust, lips moving on a recorded voice. Copy the folder, then change the character, not the machinery. Run with Blender's own Python: `Blender -b -P scene.py -- <first frame> <last frame> <width> <height> <samples> <out folder> [frame,frame…]`; `film.sh <out folder> <film.mp4>` renders and mixes the whole film.

| File | What it does |
|---|---|
| `sculpt.py` | the clay: distance fields on a grid (`Clay`: `ball`, `limb`, `tube`, `add`, `carve` with a smooth blend, `mesh`), turned into one mesh; materials (skin with subsurface and soft blush zones, stripes, eye with its iris and pupil painted in the material) |
| `model.py` | the character: head as a function of the mouth shape, eyes, lids, lashes, brows, hair in locks, body in one skin with real hands, clothes cut around the body with a thickness, socks, shoes |
| `rig.py` | the bones and the skin that follows them (dual quaternions), arms and legs that reach a target, fingers that curl, blinks, brows, one head per mouth shape, the studio; the model is cached in `model.blend` and rebuilt only when `model.py` or `sculpt.py` change |
| `scene.py` | the acting: key poses on a time line, springs between them, lip sync from the words and the loudness of the voice; the voice is read from the folder `$VOICE` (default `voice/`): one wav per line and the `words.json` written by `capy explain voice` |
| `stretch.py` | measures how far the skin stretches on every frame (a tear shows as a jump) |
| `film.sh` | renders in three parallel chunks, retries a chunk if Blender crashes, refuses to mux a film with a frame missing, adds the voice |

## 1. Model one skin, never parts stuck together

- **The body is one surface.** Torso, neck, shoulders, arms, wrists, palms and fingers are blended into a single distance field (`add` with a blend radius), so an arm comes out of the shoulder and a cheek melts into the face. Separate meshes only for what is separate in life: eyeballs, hair, clothes, shoes.
- **The face is carved, not decorated.** Eye sockets carved, then lids as a shell around the eyeball with an almond opening; the mouth is a real opening with lips, teeth, tongue and corners; nose with nostril wings; ears with their hollow. Brows and lashes are tapered strands.
- **The iris is painted in the eye's material** (angle to the gaze direction), never a disc placed on the ball: a disc shows its edge from the side.
- **Hands with real fingers, apart at rest.** Five fingers of two or three segments plus a thumb. Model them clearly apart (here, base spacing 0.265 for a radius of 0.1): fingers that touch in the model fuse into one block, and when the rig spreads them a web of skin appears between them.
- **Clothes are the body, a little larger, hollowed out**, cut by planes, with a hem that has thickness and a few folds from a noise. Cut each sleeve on its own arm only: a plane that crosses the torso cuts a hole in the shirt.
- **Hair is many tapered, curved locks** starting from a crown, over a cap pulled in tight; rows that cover the temples, sideburns. One big lump looks like a helmet.
- **Model in a neutral pose** (arms slightly out, hand open): the rig gives every other pose.

Render four views (face, three-quarter, profile, back) and a face close-up after every change, at full size, and look at shoulders, hands, mouth, lids and seams before anything else. The character is shown to the user alone, before any film.

## 2. Make it move

- **Bones and skin.** Each bone is a segment with a radius; a vertex follows the nearby bones with weights that fall fast with distance, and one side's arm never pulls the other side. Skinning is done with dual quaternions so elbows and wrists do not collapse. Each bone's quaternion must be taken in the same hemisphere as **its parent's**: aligned with the pelvis instead, a hand turned far round flips sign and the fingers tear for one frame.
- **Arms and legs reach targets** (two bones and a pole for the elbow or knee); feet stay planted.
- **Fingers.** Each finger curls about its own axis (perpendicular to its own rest direction and to the palm), never about one axis for the whole hand, or folded fingers point sideways. Spread closes as the finger folds. The thumb lies across the palm before it bends. Name hand shapes once (rest, wave, one, two, offer, heart, stop) and reuse them.
- **The mouth is a replacement head**: the head is rebuilt for each mouth shape (opening, width, smile) on a coarse grid of values and cached; only the one in use is rendered, like the spare faces of stop-motion.
- **Lids are half shells that rotate** over the eye; the lashes are the lid's edge and are moved with it, frame by frame.
- **Acting.** Key poses on a time line (lean into the question, look away to think, count on the fingers, pull back in disgust), joined by springs, one per channel: the head leads, the hands follow, fingers trail a little behind the hand. Add breathing, blinks at chosen moments, a small nod on stressed syllables.
- **Lip sync.** From each word's letters a few mouth shapes (open vowels, round vowels, closed b/p/m, f/v), placed across the word's time, multiplied by the loudness of the voice and smoothed. Start the words at the real start of the voice in the file, not at the time the recognizer gives.

## 3. Check before showing

1. **Hands sheet**: every hand shape from three sides. Look for fused fingers, fingers folded sideways, a thumb in the palm.
2. **Stretch on every frame** (`stretch.py`): the 99.99th percentile of edge length over rest length. Around 2 to 3 is normal; a jump (13 here) is a tear.
3. **The rendered film**: one frame in four on a sheet, the frame-to-frame difference (no frozen frame, no isolated jump), and the silences of the sound against the poses.
4. Blender can crash inside Cycles while three renders share the GPU: `film.sh` retries a chunk and checks that every frame is there. A film that is shorter than its sound is a missing chunk, not an edit.

Cost: about 3 s a frame on an Apple M5 at 1280×720 and 40 samples, three chunks at once; 11 seconds of film take 12 minutes.

## 4. The voice

The local voice model reads well but does not act: asked for amazement or disgust, it changes the speaker instead of the emotion, and an interjection ("Beurk !", "Pouah !") comes out read, not played. Several takes per line, each with its acting direction, were measured (timbre close to the chosen voice, pitch range, loudness range, words recognised) and still judged unconvincing. Tell the user so at once, and offer what acts: a recorded voice (provider `files`, one file per line; anyone who can play the part) or a service that takes acting tags in the text. Never promise emotion from the local model.
