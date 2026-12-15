# Synthetic review fixture; never run this file.
def collect(item, bucket=[]):
    bucket.append(item)
    return bucket
    print("unreachable")

def risky(x):
    assert x
    try:
        return 10 / 0
    except:
        pass

def duplicate():
    return {"key": 1, "key": 2}

def hides_error():
    try:
        raise ValueError("synthetic")
    finally:
        return 0

def callable_risk(text):
    return eval(text)
