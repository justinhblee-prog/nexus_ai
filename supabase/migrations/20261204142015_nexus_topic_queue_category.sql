ALTER TABLE public.shorts_topic_queue
  ADD COLUMN IF NOT EXISTS category text NOT NULL DEFAULT '';
ALTER TABLE public.shorts_topic_queue
  ADD CONSTRAINT shorts_topic_queue_category_length
  CHECK (char_length(category) <= 128);
