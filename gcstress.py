"""pytest plugin: Python tidies up all the time (GC_EVERY allocations), also on other threads, so that what depends on its timing happens soon."""
import gc, os, threading, random, time
def pytest_configure(config):
    gc.set_threshold(int(os.environ.get('GC_EVERY', '40')), 2, 2)
    if os.environ.get('GC_THREAD'):
        def run():
            while True:
                time.sleep(random.random() * 0.02); gc.collect(0)
        threading.Thread(target=run, daemon=True, name='gc-stress').start()
