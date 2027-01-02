# Verbatim ASR excerpts

Copied mechanically from the project transcript (bundled as transcript-full.txt) for the timestamp windows this skill relies on, in hh:mm:ss.mmm. No wording was edited; ASR spelling errors remain (for example Ousterhout, Claude Code and mattpocock/skills are mis-spelled by the ASR).

[00:00:00.200] Wonderful. I have a message for you that I hope will be a comforting message for folks
[00:00:07.320] who believe that their skill set is no longer worth anything in this new age, which is I
[00:00:14.040] believe that software fundamentals matter now more than they actually ever have. And I'm
[00:00:20.960] a teacher and I've been recently teaching a course called Claude Code for Real Engineers,
[00:02:20.260] And he has a definition for
[00:02:22.380] what bad code looks like.
[00:02:25.310] He calls it complex code.
[00:02:26.750] Complexity is anything related to the structure
[00:02:28.530] of a software system that makes it
[00:02:30.390] hard to understand and modify the system, right? So a bad code base is a code base that's hard to
[00:02:36.370] change. If you can't change a code base without causing bugs, then it's a bad code base. Good
[00:02:41.750] code bases are easy to change. So I thought, oh, that was good. Let's try another book. Let's try
[00:03:23.250] Now, there's an idea that sort of drives
[00:03:26.130] the specs to code movement,
[00:03:27.830] which is that code is cheap.
[00:03:30.190] Raise your hand if you've heard that phrase before, that code is cheap.
[00:03:32.770] Yeah.
[00:03:34.920] Well, I don't think this is right.
[00:03:37.520] I think code is not cheap.
[00:03:39.360] In fact, bad code is the most expensive it's ever been.
[00:03:43.500] Because if you have a code base that's hard to change,
[00:03:45.800] you're not able to take all of the bounty that AI can offer.
[00:03:50.040] Because AI in a good code base actually does really, really well.
[00:03:55.150] And this means good code bases matter more than ever,
[00:03:57.930] which means software fundamentals matter more than ever.
[00:04:00.400] That's the thesis of this talk.
[00:04:02.740] So let's actually get into practical stuff.
[00:05:27.220] don't share a design concept. So I came up with a skill. This skill is very, very simple. It's
[00:05:33.520] called Grill Me, and it looks like this. Interview me relentlessly about every aspect of this plan
[00:05:40.480] until we reach a shared understanding. Walk down each branch of the design tree, which is another
[00:05:45.520] thing from Frederick P. Brooks, resolving dependencies between decisions one by one.
[00:05:50.550] This skill is like, the repo containing this skill has like 13,000 stars or something. It just
[00:05:55.610] went nuts went viral people love this thing it these couple of lines
[00:06:00.000] means the AI asks you like 40 questions, 60 questions. I've had it ask people 100 questions
[00:07:52.840] And so, I went back to domain-driven design.
[00:07:56.560] DDD.
[00:07:57.860] This is something I'm still kind of on the edge of exploring.
[00:08:00.000] everything I'm reading about DDD is just music to my ears. I freaking love it. And DDD has a
[00:08:06.850] concept of a ubiquitous language. With a ubiquitous language, conversations among developers and
[00:08:14.340] expressions of the code and conversations with domain experts are all derived from the same
[00:08:18.280] domain model. It's essentially a markdown file full of a list of terms that you and the AI have in
[00:08:23.920] common. And you really focus on those terms and you really make sure that they're aligned with
[00:08:28.540] what it actually means and you use them all the time in the code when you're talking about the
[00:08:33.100] code when you're talking to domain experts or in our case when you're talking with ai so i made a
[00:08:38.180] skill this skill is the ubiquitous language skill basically just scans your code base looks for
[00:08:44.790] terminology and then creates a markdown file creates the ubiquitous language markdown file a
[00:08:51.350] bunch of markdown tables with all of the terminology and this then i pass it to the ai
[00:08:56.470] and I'm able to read it too
[00:08:59.090] and I actually
[00:09:00.000] have it open all the time when I'm grilling with the AI and planning and that. What I noticed by
[00:09:04.700] reading the thinking traces of the AI, it not only improves the planning, but it allows the AI to think
[00:09:10.340] in a less verbose way and actually means that the implementation is more aligned with what you
[00:09:15.840] actually planned. So this has absolutely been a powerhouse. It's been unbelievably good. So that's
[00:09:21.620] tip number two, create a shared language with the AI. So okay, let's imagine that you've aligned
[00:09:40.660] thing that we can do to make that
[00:09:42.320] better, which is we can use feedback loops.
[00:09:45.100] We can use static types,
[00:09:47.160] you know, if you're not using TypeScript,
[00:09:48.560] that's crazy.
[00:09:50.520] If you're not using, if you're building
[00:09:52.720] a front-end app and you're not giving it
[00:09:54.220] the LLM access to the browser so it can look around,
[00:09:57.160] it absolutely needs that.
[00:09:58.660] and you obviously
[00:10:00.000] also need automated tests. And one sort of thing I notice here is that even with these feedback
[00:10:08.760] loops, the LLM doesn't use them very well. It doesn't kind of like get the most out of its
[00:10:14.400] feedback loops in the way that a veteran developer would. And so it does, what it tends to do is just
[00:10:19.040] does way too much at once. It will produce huge amounts of code and then think, oh, I should probably
[00:10:24.720] type check that actually. Or I should, you know, maybe check a test on that or maybe do something
[00:10:29.120] and this in the pragmatic programmer they describe as outrunning your headlights as essentially
[00:10:35.570] driving too fast because the rate of feedback is your speed limit the rate of feedback is your
[00:10:43.430] speed limit which means that you should be testing as you go taking small deliberate steps
[00:10:48.430] and the ai by default is really not very good at that so skill number three is tdd you should be
[00:10:55.260] using test-driven developments because TDD forces the
[00:11:00.000] LLM to really take small steps. You create a test first, you make that test pass, and then you
[00:11:07.380] refactor the code to make it nicer and consider the design. But the issue here is that testing is
[00:12:19.400] again we go to John Osterhout he talks about having deep modules in your code
[00:12:25.660] base not shallow modules not lots of modules that expose type kind of lots of functions they should
[00:12:32.800] be relatively few large deep modules with simple interfaces let's compare them quickly deep modules
[00:12:40.120] lots of functionality hidden behind a simple interface hiding the complexity you can look
[00:12:46.140] inside the deep module if you want to but you don't need to you can just use the interface
[00:12:49.400] shallow modules not much functionality complex interface and I just wait for you
[00:14:08.860] Well, I've got a skill for that.
[00:14:10.760] Improve code base architecture.
[00:14:12.720] Turns out it's quite complicated to do this, but it's a set of steps that you can reusably do again and again.
[00:14:20.420] You just sort of explore the code base, look for opportunities where there's code that's kind of related,
[00:14:26.620] and wrap all of that in a deep module.
[00:14:28.280] and this is a testable code base because the boundaries around this code are so so simple
[00:14:35.380] you test at the interface you verify using that interface and you're good to go and so this is a
[00:14:40.660] code base that rewards tdd but how about failure mode number six which is your okay let's say your
[00:15:20.530] it also means you can kind of treat these modules
[00:15:23.730] or these deep modules as gray boxes.
[00:15:27.460] You can kind of say, okay, I'm going to just design the interface, but I'm not going to worry too much or not review the implementation too much.
[00:15:36.700] You can do this, obviously, with things that are less critical in your application.
[00:15:40.480] You can't do this with various things like finance or whatever.
[00:15:44.160] But in many, many modules in your app, you don't need to think about the implementation too much as long as you have a testable boundary outside the module and as long as you understand its purpose and can design it from the outside.
[00:15:55.060] I have found this has really saved my brain because I can just go, okay.
[00:16:00.000] The AI, I'll let you handle what's inside the big blob.
[00:16:02.820] I'm just going to test from the outside and verify it.
[00:16:06.020] So that's tip number five.
[00:16:07.400] Design the interface, delegate the implementation.
[00:16:12.020] But this means that whenever we're touching the code,
[00:16:34.520] being modified. I'm thinking about them all the time. And this comes from Kent Beck. Invest in
[00:16:39.570] the design of the system every day. And this is the core of it, right? Because specs to code,
[00:16:45.830] we are not investing in the design of the system. We are divesting from it. We're getting rid of that.
[00:16:52.280] Whereas this, I think, is absolutely key. And so code is not cheap. That's the message I
[00:17:00.000] want you to take away. Code is important. And if we think about AI as a really great on-the-ground
[00:17:06.240] programmer, a kind of tactical programmer, a sergeant on the ground making the code changes,
[00:17:12.900] you need someone above that. You need someone thinking on the strategic level. And that's you.
[00:17:19.540] And that requires software fundamental skills that we've been using for 20 years, for longer.
[00:17:26.340] Now, if you were interested in any of the skills I put up here, it's in the GitHub repo, Matt
