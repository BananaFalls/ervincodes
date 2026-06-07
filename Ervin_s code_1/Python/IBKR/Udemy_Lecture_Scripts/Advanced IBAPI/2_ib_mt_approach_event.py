# -*- coding: utf-8 -*-
"""
Multithreading approach - Generate random integers and identify first 10 integers
                          which are greater than 100 and divisible by 5

@author: Mayank Rasu (http://rasuquant.com)
"""

import random
import time
import threading
import copy

nums = []
random_int = 0

def randNum():
    global random_int
    while not event.is_set():
        random_int = random.randint(1,10000)
        print(random_int)
        time.sleep(0.1)
        
def condition():
    global nums
    while len(nums) < 10:
        temp_int = copy.deepcopy(random_int)
        #deepcopy is required as we don't want the global variable to change midway checking the conditions
        if temp_int > 100 and temp_int%5==0 and temp_int not in nums:
            nums.append(temp_int)
    event.set()
            
def display():
    while not event.is_set():
        print("{} integers identified so far".format(len(nums)))
        print(nums)
        time.sleep(3)

event = threading.Event()
        
stream_thread = threading.Thread(target=randNum)
stream_thread.start()

cond_thread = threading.Thread(target=condition)
cond_thread.start()

disp_thread = threading.Thread(target=display)
disp_thread.start()
