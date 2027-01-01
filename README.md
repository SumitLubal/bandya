<div align="center">

# Bandya

**A desk robot with six motors and too many opinions.**

<a href="https://sumitlubal.github.io/bandya/"><img src="docs/media/dance.webp" width="840" alt="Bandya, a white robot arm with an orange claw, dancing while the room changes colour"></a>

### [▶ Play with him in your browser](https://sumitlubal.github.io/bandya/)

Make him dance, play piano, lose at rock paper scissors, or sulk. The room changes colour with his mood. Nothing to install.

</div>

Bandya is an [SO-101](https://github.com/TheRobotStudio/SO-ARM100) robot arm that listens, talks back and acts out his feelings. Ask him the same thing five times and he turns his back on you until you say sorry.

Speech, language model, vision and voice all run on your own PC. Nothing goes to the cloud.

## He plays a real phone

<table><tr>
<td width="42%"><a href="https://sumitlubal.github.io/bandya/assets/bandya-piano.mp4"><img src="docs/media/piano-real.gif" alt="The real arm tapping a phone piano with a stylus"></a></td>
<td><img src="docs/media/piano-sim.webp" alt="The simulated arm playing an air piano"><br><br>
He holds a stylus and taps the piano app. The phone reports where each tap landed, and he corrects his aim as he plays. Across six songs he hit <b>292 of 294 notes</b>.<br><br>
<a href="https://sumitlubal.github.io/bandya/assets/bandya-piano.mp4">Watch the video with sound</a></td>
</tr></table>

## What he can do

| | |
|---|---|
| **Talk** | Ask questions or give orders, and interrupt him mid-sentence. He remembers what you tell him to. |
| **Move** | 40 moves, including bhangra, a snake dance, a facepalm and a dramatic death |
| **See** | Follows your face and reads hand signs: wave, high five, fist bump, thumbs up. Pictures are never saved. |
| **Play** | Rock paper scissors, an air piano with 15 invisible keys, and the phone piano |
| **Feel** | Gets annoyed, sulks, forgives, and gets bored when nobody talks to him |

## Run it

You need Linux, Python 3.12 and about 11 GB of disk space. An NVIDIA card makes him much quicker to answer.

```bash
git clone https://github.com/SumitLubal/bandya.git
cd bandya
./setup.sh            # no NVIDIA card: ./setup.sh --cpu
./start.sh --sim      # practice mode, no arm needed
```

His window opens at `http://127.0.0.1:7871`. Press **Wake the arm**, then say "Bandya, dance!" or type it. `./stop.sh` turns everything off.

### With a real arm

1. Build an SO-101 and calibrate it with [LeRobot](https://huggingface.co/docs/lerobot/so101), using the id `follower`. This was built against LeRobot 0.7.2, installed in `~/lerobot/.venv`.
2. Clamp the arm to the table and clear 60 cm around it.
3. Run `./start.sh`.

| Setting | Default | What it is |
|---|---|---|
| `BANDYA_ROBOT_PY` | `~/lerobot/.venv/bin/python` | Python that has LeRobot installed |
| `BANDYA_ARM` | `/dev/ttyACM0` | The arm's USB port |
| `BANDYA_ARM_ID` | `follower` | The id you calibrated with |

> [!WARNING]
> This moves real motors. Keep the 12 V switch within reach. If you moved the arm by hand, switch its power off and on before waking it.

## How he stays out of trouble

Only `body.py` can move the motors, and it runs separately from everything else.

- He wakes only if the supply reads 11.2 to 12.7 V and every servo is at 50 °C or below.
- Every pose is checked against a model of the arm, so he stays 45 mm above the table while awake.
- If something blocks him, he freezes.
- If a servo reaches 58 °C, he folds down and rests.
- If the app goes quiet for 3 seconds, he folds down by himself.
- **STOP**, or the space bar, freezes him at once.

`test_body.py` breaks each of these on purpose, using a pretend arm:

```bash
.venv/bin/python test_body.py safety
.venv/bin/python test_body.py moves 0      # 0 to 4, a fifth of the moves each
BANDYA_PORT=5600 .venv/bin/python test_piano.py twinkle
```

## Make him yours

| File | Change |
|---|---|
| `lines.py` | What he says, and his personality |
| `moves.py` | His moves. Run `python moves.py` to check a new one is safe |
| `piano.py` | Songs, written as simple note names |
| `sounds/` | Drop in your own `.wav` laughs and sneezes |
| `docs/` | The browser version. `tools/export_web.py` refreshes its moves |

He can also swear. It is off until you choose **Gaali mode** in Settings.

The phone piano in `tools/pen.py` was tuned for one Galaxy S25 Ultra and its S Pen. Another phone will need new key positions and some patience. One song, `jinglereal`, needs a recording that is not included.

## Credits

- Arm design and 3D model: [SO-ARM100](https://github.com/TheRobotStudio/SO-ARM100) by TheRobotStudio, Apache 2.0. The web model is a simplified version.
- Runs on [LeRobot](https://github.com/huggingface/lerobot), [Ollama](https://ollama.com) with Gemma, [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [Kokoro](https://github.com/thewh1teagle/kokoro-onnx), [Piper](https://github.com/rhasspy/piper) and [MediaPipe](https://github.com/google-ai-edge/mediapipe).
- Browser 3D: [three.js](https://threejs.org), MIT. Fonts: Saira and Baloo 2, SIL Open Font License.
- Dhol-tasha recordings: archive.org, CC0. See `phone/tracks/dhol`.
- Laughs, sobs and sneezes: [Nonspeech7k](https://zenodo.org/records/6967442), CC BY 4.0, trimmed and levelled. See [`sounds/CREDITS.txt`](sounds/CREDITS.txt).
