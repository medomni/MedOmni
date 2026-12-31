#!/bin/bash
# calls the viewer cannot read, then an answer with nothing in it
abra look_around '{}' || true
abra set_viewport_slice 'slice ten' || true
abra set_window_level '{"window_width": "wide"}' || true
abra submit_answer '[]' || true
abra submit_answer '{}' || true
