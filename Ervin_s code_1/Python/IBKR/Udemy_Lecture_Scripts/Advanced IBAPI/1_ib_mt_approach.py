# -*- coding: utf-8 -*-
"""
Multithreading approach - Generate random integers and identify first 10 integers
                          which are greater than 100 and divisible by 5

@author: Mayank Rasu (http://rasuquant.com)
"""

import random
import time
import threading

nums = []
random_int = 0

def randNum():
    global random_int
    while True:
        random_int = random.randint(1,10000)
        time.sleep(0.1)
        
def condition():
    global nums
    while len(nums) < 10:
        if random_int > 100 and random_int%5==0 and random_int not in nums:
            nums.append(random_int)
            
def display():
    while True:
        print("{} integers identified so far".format(len(nums)))
        print(nums)
        time.sleep(3)
        
stream_thread = threading.Thread(target=randNum)
stream_thread.start()

cond_thread = threading.Thread(target=condition)
cond_thread.start()

disp_thread = threading.Thread(target=display)
disp_thread.start()
