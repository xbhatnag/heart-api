# Heart API
<img width="100" height="100" alt="Heart Logo" src="https://github.com/user-attachments/assets/d1b47c92-c852-4e74-ae9e-51158f09dd2f" />

Heart is an API for online dating that tries to encourage fairness, transparency, honesty and safety.

Curious about the technical spec? [Read it here!](https://xbhatnag.github.io/heart-api/reference/)

You can read more about the [motivation for this API](https://github.com/xbhatnag/heart-api/blob/main/MOTIVATION.md).

**The API is a work in progress. Please help make it better. Contributions are welcome!**

In a nutshell, here's how it works:
1. People host servers in their city implementing the Heart API.
2. Folks interested in dating can connect to a server and create their dating profile.
3. Folks make first impressions with each other on the server.
4. If there's mutual interest, the server reveals the contact information of the person who made the first move.
5. The rest happens outside this server - people start conversations and go on dates!

Servers can choose to implement their own custom rulesets for how they want the dating experience to work. Similarly, users can choose whichever client works for them best, regardless of the server they are connecting to.

Here's some features supported by the API that I personally like:
* **First moves incur risk**: In real life, the trust-building way to start a connection with a stranger is to take a risk. You would give them your phone number and allow them to make the next move. This API works the same way - the person making the first move is the only one who's contact information is shared.
* **Server-definable prompts**: there are very few API-mandated prompts. Servers are expected to define their own open-ended text questions and multiple-choice questions for people to fill out. This is great if you want a server that is tailored to a specific community.
* **Transparency statistics**: servers publish anonymized statistics about dating behavior on their server, accessible without a login
* **Taking breaks**: people can take breaks and stop their profile from being shown to others for as long as they like
* **Photos not required**: it is possible to create text-only dating servers that don't allow photos
* **Selfie-poses**: servers can require a person to record a selfie holding a randomly-chosen pose. The video is attached to the person's profile, giving others on the server an additional validation mechanism. This can make it easier to identify fake profiles and misleading photos.
* **Upfront declarations**: servers publish their rules, terms of service, privacy policy and statistics, accessible without a login. People can look at all the information and decide whether they want to join.
* **Custom clients**: Ideally, there would be many dating clients that work with all the dating servers. You could choose a client that shows photos last (or not at all). You could choose a client that allows you to swipe. You could choose a client that shows your dating pool in a grid. You could date from a CLI on the terminal, if you want.

And other features that I'm looking into:
* **Better moderation**: API for reporting bad behavior, manual profile verification, forced breaks
* **E2EE chats**: between people after matching
* **Casual dating features**: Location, Coordinate fuzzing, Distance approximation
* **Profile edit statistics**: # times edited, last edit date
* **Passwords to join servers**: can rotate and be shared out-of-band to discourage spam accounts

There are no public implementations of this API at the moment.
