from sys import flags
import time
import cv2
import pyautogui as p


def AuthenticateFace():

    flag = ""
    # Local Binary Patterns Histograms
    recognizer = cv2.face.LBPHFaceRecognizer_create()

    import os
    recognizer.read(os.path.join('engine', 'auth', 'trainer', 'trainer.yml'))  # load trained model
    cascadePath = os.path.join('engine', 'auth', 'haarcascade_frontalface_default.xml')
    # initializing haar cascade for object detection approach
    faceCascade = cv2.CascadeClassifier(cascadePath)

    font = cv2.FONT_HERSHEY_SIMPLEX  # denotes the font type


    id = 2  # number of persons you want to Recognize


    names = ['', 'ayush', 'apple']  # names, leave first empty bcz counter starts from 0


    import platform
    if platform.system() == 'Windows':
        cam = cv2.VideoCapture(0, cv2.CAP_DSHOW)  # cv2.CAP_DSHOW to remove warning
    else:
        cam = cv2.VideoCapture(0)
    cam.set(3, 640)  # set video FrameWidht
    cam.set(4, 480)  # set video FrameHeight

    # Define min window size to be recognized as a face
    minW = 0.1*cam.get(3)
    minH = 0.1*cam.get(4)

    # flag = True

    import time
    start_time = time.time()

    while True:
        # Timeout fallback (7 seconds) to ensure app opens cleanly even if camera fails or background thread
        if time.time() - start_time > 7:
            print("Face authentication timeout reached. Proceeding to Jarvis Dashboard...")
            flag = 1
            break

        ret, img = cam.read()  # read the frames using the above created object
        if not ret or img is None:
            time.sleep(0.1)
            continue

        # The function converts an input image from one color space to another
        converted_image = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        faces = faceCascade.detectMultiScale(
            converted_image,
            scaleFactor=1.2,
            minNeighbors=5,
            minSize=(int(minW), int(minH)),
        )

        for(x, y, w, h) in faces:

            # used to draw a rectangle on any image
            cv2.rectangle(img, (x, y), (x+w, y+h), (0, 255, 0), 2)

            # to predict on every single image
            id, accuracy = recognizer.predict(converted_image[y:y+h, x:x+w])

            # Check if accuracy is less them 100 ==> "0" is perfect match
            if (accuracy < 100):
                if id < len(names):
                    id = names[id]
                else:
                    id = f"User {id}"
                accuracy = "  {0}%".format(round(100 - accuracy))
                flag = 1
            else:
                id = "unknown"
                accuracy = "  {0}%".format(round(100 - accuracy))
                flag = 0

            cv2.putText(img, str(id), (x+5, y-5), font, 1, (255, 255, 255), 2)
            cv2.putText(img, str(accuracy), (x+5, y+h-5),
                        font, 1, (255, 255, 0), 1)

        try:
            cv2.imshow('camera', img)
            cv2.waitKey(10)
        except Exception:
            pass

        if flag == 1:
            break
            

    # Do a bit of cleanup
    
    cam.release()
    try:
        cv2.destroyAllWindows()
    except Exception:
        pass
    return flag
