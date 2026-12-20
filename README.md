# AI plays GTA

**Content:**
1. [Record data](#data)
2. [Dataset browser](#apps)
3. [Train model](#train)


The goal of this project is to develop a self-driving car in Grand Theft Auto V like in this example:

![gta-self-driving](img/gta-self-driving.gif)

* [Tuto - Python Plays: Grand Theft Auto V](https://pythonprogramming.net/more-interesting-self-driving-python-plays-gta-v/)
* [sentdex Github](https://github.com/sentdex/pygta5/)
* [Youtube channel - Python Plays: Grand Theft Auto V](https://www.youtube.com/playlist?list=PLQVvvaa0QuDeETZEOy4VdocT7TOjfSA8a)
* [Self-driving motorbike video](https://youtu.be/nWJZ4w0HKz8?t=810)

## 1. <a name="data"></a>Record data

### Record display

The first challenge is to record the display to replay it for further analysis: see [xbox_remote](xbox_remote).

![start-button pause test](img/start_pause_test.jpg)

*Four frames from the "start-button pause test" session (2026-12-20): 491 frames at 320x180, 14.9 fps,
33 s of driving in 3 segments, because recording paused each time Start opened GTA's pause menu.*


### Record controller

**Xbox Series X|S:** [xbox_remote](xbox_remote) records the Remote Play window together with the
Xbox controller plugged into the PC (sticks and triggers as analog values), with no adapter needed.
`--legacy` writes the 9-class keyboard format below, so the old pipeline still works.

**Keyboard:** [1_collect_data](1_collect_data) records the screen with the keys pressed
([PyWin32](https://pypi.org/project/pywin32/)).

The earlier PS4 setup (PS4 Remote Play, PS4Macro controller recordings, keyboard adapter) is kept
on the [`ps4` branch](https://github.com/slevin48/gta/tree/ps4).

**/!\\** Map A to Q on French keyboard!!!


## 2. <a name="apps"></a>Dataset browser

```
python dataset_browser/app.py
```

opens http://localhost:8048 in your web browser, with every session from `xbox_remote/training_data`
and `training_data` listed by date. Play a session back at its recorded speed or step frame by frame,
and see the controller (sticks, triggers, buttons) or the ZQSD keys for each frame. The timeline shows
steering, throttle and brake for the whole session, with pause gaps marked; click or drag it to seek.
`--data <folder>` browses other folders. It needs only numpy and opencv-python.

![dataset browser](img/dataset_browser.jpg)


## 3. <a name="train"></a>Train model 

### Tensorflow

1 epoch only with [training0.py](2_train_model/training0.py)

Tensorflow on i7-6700HQ CPU @ 2.60GHz / 8Go RAM
21 steps == 6m 27s
![training0.png](img/training0.png)

I stopped it to train on my GPU instead

Tensorflow on NVIDIA GeFOrce GTX 960M
21 steps == 3m 40s
92 steps == 17m 6s
![training1.png](img/training1.png)

## Sources: 
* [Building a Self-Driving Vehicle in GTA-V Using Deep Learning and Convolutional Neural Network](https://medium.com/@alzaibnasiruddin/building-a-self-driving-vehicle-in-gta-v-using-deep-learning-and-convolutional-neural-network-696b38b4c81e)
* https://github.com/Alzaib/Autonomous-Self-Driving-Car-GTA-5
* https://medium.com/@alexlau27/playing-ps4-with-tensorflow-2-1-and-alexnet-2aeec0e2a5d8
* https://github.com/komefai/PS4Macro
* https://github.com/starshinata/PS4-Keyboard-and-Mouse-Adapter

## Go Further:

### Python plays GTA V

[GTA_5_steering.ipynb](Autonomous-Self-Driving-Car-GTA-5/GTA_5_steering.ipynb)

### [Playing for Data: Ground Truth from Computer Games](https://download.visinf.tu-darmstadt.de/data/from_games/index.html)
* https://bitbucket.org/visinf/projects-2016-playing-for-data/src/master/
* https://arxiv.org/abs/1608.02192
* http://download.visinf.tu-darmstadt.de/data/from_games/data/eccv-2016-richter-playing_for_data.pdf

| GTA driving data                  | semantic sampling                         | 
| ----------------------------------|:-----------------------------------------:|
| ![gta image](img/17086_image.png) | ![semantic sampling](img/17086_label.png) |
| ![gta image](img/16116_image.png) | ![semantic sampling](img/16116_label.png) |

### [LiDAR-GTA-V](https://github.com/UsmanJafri/LiDAR-GTA-V)
![LiDAR sample traffic](https://github.com/slevin48/LiDAR-GTA-V/raw/master/samples/LiDAR%20Sample%20-%20Traffic.png)

### [Precise Synthetic Image and LiDAR (PreSIL) Dataset](https://uwaterloo.ca/waterloo-intelligent-systems-engineering-lab/projects/precise-synthetic-image-and-lidar-presil-dataset-autonomous) from Waterloo Intelligent Systems Engineering Lab

![](https://uwaterloo.ca/waterloo-intelligent-systems-engineering-lab/sites/ca.waterloo-intelligent-systems-engineering-lab/files/resize/uploads/images/000342-500x281.png)

![](https://uwaterloo.ca/waterloo-intelligent-systems-engineering-lab/sites/ca.waterloo-intelligent-systems-engineering-lab/files/resize/uploads/images/342-pc-500x285.png)

Linearized Depth Map (~~Grey and~~ Colour)

![](https://uwaterloo.ca/waterloo-intelligent-systems-engineering-lab/sites/ca.waterloo-intelligent-systems-engineering-lab/files/resize/uploads/images/342-depth-color-500x281.png)

Object Instance Segmentation

![](https://uwaterloo.ca/waterloo-intelligent-systems-engineering-lab/sites/ca.waterloo-intelligent-systems-engineering-lab/files/resize/uploads/images/342-segimg-500x281.png)

## More inspiration:

* https://github.com/aitorzip/DeepGTAV
* https://github.com/aitorzip/VPilot
* https://github.com/cpgeier/SantosNet
* https://ps4mousetocontroller.com/download.jsp
* [OpenCV Python Tutorial - Find Lanes for Self-Driving Cars](https://www.youtube.com/watch?v=eLTLtUVuuy4&ab_channel=ProgrammingKnowledge)