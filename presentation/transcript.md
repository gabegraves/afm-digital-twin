# AFM digital twin in Python

Gabe Graves  
Microscopy Hackathon 3, Project 2.7

Here’s a line I scanned with a simulated atomic force microscope. There’s a dip on the left, and another over here.

They’re both about a nanometer deep. I built this digital twin with separate models of the sample and microscope. I gave it just one pit.

The tip sits on a spring. The scanner moves to keep the bend constant. If the tip sinks in, I see a dip.

Here are two passes at a much lighter load. Watch the faster one. The force drops to zero. The tip loses contact for twelve pixels.

Now I’ll keep the scan slow. With the Python A P I, I’ll cut the original load to one eighth.

Watch the first dip. This time it’s barely a quarter of a nanometer deep.

Now look at the second one. See how the two traces lie right on top of each other? That’s where I cut the pit.

Here’s the sample I gave the simulator. That patch on the left is perfectly flat. Its elastic modulus is a tenth of the rim’s.

From those two scans, I can estimate the surface height at zero load. That puts the patch level with the rim again.

Now I’ll add a little attraction and repeat both scans. At half a nanonewton, my prediction matches a third scan to within twenty-three point four picometers.

My estimate for the flat patch is three hundred seventy-eight picometers too low. That leaves nearly three hundred picometers of false dip below the rim. I’d measure the pull-off force before trusting that dip.
