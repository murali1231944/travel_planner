from celery import Celery

# Assume Redis is running on the default port in WSL, accessible from Windows
# If your Redis is on a different host or port, change the URL.
REDIS_URL = "redis://localhost:6379/0"

# Create the Celery application instance
# The first argument is the name of the current module, which is standard practice.
# The 'broker' is the messenger (Redis) that delivers task messages.
# The 'backend' is the database (also Redis) that stores the results of tasks.
celery = Celery(
    __name__,
    broker=REDIS_URL,
    backend=REDIS_URL
)

# Optional: If your tasks are in a specific module, you can tell Celery to look there.
# This helps with auto-discovery.
celery.conf.update(
    imports=('clustering',),
)

if __name__ == '__main__':
    celery.start()
