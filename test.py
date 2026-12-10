"""Run the prompt on a single image and report how long the model took.

Fill in MODEL below, then:
    python run_one_image.py
    python run_one_image.py --image "png/035_01_no pt.png"
"""
import argparse

from llm_runner import ModelConfig, build_agent, load_prompt, run_on_image, save_result

# Fill in the model to test (fields are described in llm_runner.ModelConfig).
MODEL = ModelConfig(
    model_id="unsloth/Qwen4-35B-A3B-GGUF:UD-IQ4_XS",
    base_url="http://localhost:8000/v1",
    api_key="local",  # the local server ignores it, but the SDK refuses an empty key
    settings={},
    json_mode=True,
    retries=0,
    analysis_tool=True,  # let the model call save_analysis_image
    overlay_feedback=True,  # return the rendered overlay to the model
)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--image", default="png/007_01.png")
    p.add_argument("--prompt", default="prompt.md")
    p.add_argument("--out", default="results", help="folder for the JSON result and analysis images")
    args = p.parse_args()

    run = run_on_image(
        build_agent(MODEL),
        load_prompt(args.prompt),
        args.image,
        out_dir=args.out,
        overlay_feedback=MODEL.overlay_feedback,
    )
    path = save_result(run, args.out)

    print(f"image:    {run.image}")
    print(f"model:    {run.model}")
    print(f"time:     {run.elapsed_s:.2f} s  ({run.requests} request(s))")
    print(f"tokens:   input={run.input_tokens} output={run.output_tokens}")
    print(f"saved:    {path}")
    print(f"analysis: {run.analysis_dir or '(tool not called)'}  ({len(run.analysis_calls)} tool call(s))")
    if run.result is not None:
        print("\n--- result ---\n" + run.result.model_dump_json(indent=2))
    else:
        print(f"\nInvalid reply: {run.error}")
        print("\n--- raw reply ---\n" + run.raw_text)


if __name__ == "__main__":
    main()
