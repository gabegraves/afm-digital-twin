# Indentation in contact-mode atomic force microscopy

Gabe Graves · Microscopy Hackathon 3 · 2.7

This is a simulation. GPT-6.3 Astra wrote the script and generated the figures from the Python API. Chatterbox synthesized the narration.

The two contact scans differ only in load. The final example adds 0.25 nN adhesion to the sample and repeats both scans. The cantilever drawing illustrates the mechanism. Vertical movement and contact width are enlarged.

**00:00**  Here’s a line I scanned with a simulated atomic force microscope. There’s a dip here on the left, and another one over here.

**00:10**  They’re both about a nanometer deep. But when I made this sample in Python, I only put in one pit.

**00:19**  The tip sits on the end of a spring. As it crosses the sample, the microscope moves up and down to keep the spring bent by the same amount.

**00:30**  I’m plotting that motion. So if the tip sinks into a softer material, it looks just like a change in height.

**00:39**  I’ll go over the same line again. The only thing I’m changing here is how hard the tip presses. I’ve cut the force to an eighth of what it was.

**00:51**  Watch the first dip. This time it’s barely a quarter of a nanometer deep.

**00:59**  Now look at the second one. The two traces lie right on top of each other. That’s where I cut the pit.

**01:09**  Here’s the sample I gave the simulator. That patch on the left is perfectly flat. It’s ten times softer than the material around it.

**01:20**  From those two scans I can work out where the surface would be if the tip exerted no force. That puts the patch back level with its neighbors.

**01:31**  Now I’ll change one thing in the sample. I’m adding a small attraction between the tip and the surface. That pulls the tip further in.

**01:42**  I’ve run the same calculation again, and there’s still a dip on the left. Almost a third of a nanometer, on a surface I made flat.
