import type { AssessmentQuestion, CourseModule, InterviewQuestion } from '../types';

export const CAREER_EXPLORER_ROLES = [
  {
    role: 'Frontend Developer',
    description: 'Build beautiful, interactive user interfaces for modern web applications using HTML, CSS, JavaScript, and React.',
    skills: ['HTML5', 'CSS3', 'JavaScript', 'TypeScript', 'React.js', 'Tailwind CSS'],
    learningPath: 'Web Basics → Modern JS → React Architecture → UI Frameworks → Placement Prep',
    opportunities: 'Frontend Engineer, UI Developer, React Developer (Avg Salary: $95K/yr)'
  },
  {
    role: 'Backend Developer',
    description: 'Design and build secure, scalable servers, databases, and APIs to power web and mobile systems.',
    skills: ['Node.js', 'Express.js', 'Python', 'SQL', 'MongoDB', 'REST APIs'],
    learningPath: 'Server Fundamentals → Database Modeling → Security & Auth → System Design',
    opportunities: 'Backend Engineer, API Engineer, Database Administrator (Avg Salary: $105K/yr)'
  },
  {
    role: 'Full Stack Developer',
    description: 'Master both client-side and server-side development to build end-to-end applications independently.',
    skills: ['React.js', 'Node.js', 'Express.js', 'MongoDB', 'System Design', 'Git'],
    learningPath: 'Frontend Mastery → Backend Core → Integration → Deployment & DevOps',
    opportunities: 'Full Stack Engineer, Software Engineer, Tech Lead (Avg Salary: $115K/yr)'
  },
  {
    role: 'Data Analyst',
    description: 'Analyze data sets to discover trends, create visualizations, and help organizations make better decisions.',
    skills: ['SQL', 'Excel', 'Python', 'Pandas', 'Tableau', 'Power BI'],
    learningPath: 'Data Warehousing → SQL Querying → Data Wrangling → Dashboard Design',
    opportunities: 'Data Analyst, Business Intelligence Developer (Avg Salary: $78K/yr)'
  },
  {
    role: 'Data Scientist',
    description: 'Build predictive machine learning models and apply statistical methods to solve complex data problems.',
    skills: ['Python', 'R', 'Scikit-Learn', 'Linear Algebra', 'Statistics', 'SQL'],
    learningPath: 'Statistical Modeling → ML Algorithms → Feature Engineering → Big Data Tools',
    opportunities: 'Data Scientist, ML Engineer, Quantitative Analyst (Avg Salary: $120K/yr)'
  },
  {
    role: 'AI Engineer',
    description: 'Develop and deploy artificial intelligence models, including Deep Learning, NLP, and Large Language Models.',
    skills: ['Python', 'PyTorch', 'TensorFlow', 'LLMs', 'Prompt Engineering', 'LangChain'],
    learningPath: 'ML Foundations → Deep Learning → Transformer Architectures → Generative AI API Integration',
    opportunities: 'AI Specialist, NLP Engineer, GenAI Developer (Avg Salary: $135K/yr)'
  },
  {
    role: 'DevOps Engineer',
    description: 'Automate software delivery pipelines and manage cloud infrastructure for high availability.',
    skills: ['Docker', 'Kubernetes', 'CI/CD Pipelines', 'Linux', 'Terraform', 'Shell Scripting'],
    learningPath: 'Linux Commands → Containerization → Automated Testing & Deploy → Infrastructure as Code',
    opportunities: 'DevOps Engineer, Site Reliability Engineer, Build Engineer (Avg Salary: $110K/yr)'
  },
  {
    role: 'Cloud Engineer',
    description: 'Architect and deploy applications on cloud platforms like AWS, Azure, or GCP with a focus on cost and security.',
    skills: ['AWS / Azure', 'Cloud Security', 'Networking', 'Serverless', 'Terraform'],
    learningPath: 'Cloud Core → Networking & Security → Cloud Architecture → Cost Optimization',
    opportunities: 'Cloud Architect, Cloud Engineer, AWS Administrator (Avg Salary: $112K/yr)'
  },
  {
    role: 'Cyber Security Engineer',
    description: 'Protect systems, networks, and data from digital attacks, and perform security audits and testing.',
    skills: ['Networking', 'Penetration Testing', 'Cryptography', 'Ethical Hacking', 'Linux Security'],
    learningPath: 'Network Protocol Core → Security Frameworks → Pentesting & Exploit Analysis → SecOps',
    opportunities: 'Security Analyst, Ethical Hacker, Security Engineer (Avg Salary: $108K/yr)'
  },
  {
    role: 'UI/UX Designer',
    description: 'Research, design, and prototype engaging user experiences and stunning interfaces for apps and websites.',
    skills: ['Figma', 'User Research', 'Wireframing', 'Prototyping', 'Visual Design', 'Information Architecture'],
    learningPath: 'Design Thinking → Wireframing & Prototyping → Typography & UI Kit → Usability Testing',
    opportunities: 'Product Designer, UI/UX Researcher, Visual Designer (Avg Salary: $85K/yr)'
  }
];

export const ASSESSMENT_QUESTIONS: AssessmentQuestion[] = [
  {
    id: 1,
    type: 'technical',
    question: 'Which of the following is correct about JavaScript variables?',
    options: [
      'Variables declared with "var" are block-scoped.',
      'Variables declared with "let" and "const" are block-scoped.',
      'Variables declared with "const" can be reassigned anywhere.',
      'Variables are statically typed in JavaScript.'
    ],
    correctAnswer: 1
  },
  {
    id: 2,
    type: 'technical',
    question: 'What is the time complexity of searching in a balanced Binary Search Tree (BST)?',
    options: ['O(1)', 'O(n)', 'O(log n)', 'O(n log n)'],
    correctAnswer: 2
  },
  {
    id: 3,
    type: 'logical',
    question: 'If A is taller than B, B is taller than C, and D is taller than A, who is the shortest?',
    options: ['A', 'B', 'C', 'D'],
    correctAnswer: 2
  },
  {
    id: 4,
    type: 'logical',
    question: 'Look at this series: 2, 1, (1/2), (1/4), ... What number should come next?',
    options: ['1/3', '1/8', '2/8', '1/16'],
    correctAnswer: 1
  },
  {
    id: 5,
    type: 'aptitude',
    question: 'A train 120 meters long passes a telegraph post in 6 seconds. Find the speed of the train in km/h.',
    options: ['60 km/h', '72 km/h', '80 km/h', '90 km/h'],
    correctAnswer: 1
  },
  {
    id: 6,
    type: 'aptitude',
    question: 'If 15 men can complete a project in 20 days, how many days will 10 men take to complete the same work?',
    options: ['30 days', '25 days', '15 days', '40 days'],
    correctAnswer: 0
  },
  {
    id: 7,
    type: 'communication',
    question: 'What is the most effective way to start a presentation to an executive board?',
    options: [
      'Apologize for taking their valuable time.',
      'Start reading slide bullet points immediately.',
      'State the core objective, summary findings, and value proposition up front.',
      'Ask everyone to introduce themselves for 20 minutes.'
    ],
    correctAnswer: 2
  },
  {
    id: 8,
    type: 'communication',
    question: 'A customer is angry about a delayed feature. How should you respond?',
    options: [
      'Tell them it is not your fault but the backend team\'s.',
      'Acknowledge the impact, explain the current state clearly, and provide a concrete action plan.',
      'Ignore their email until the feature is fully deployed.',
      'Promise them that it will be ready in 1 hour even if it takes 3 days.'
    ],
    correctAnswer: 1
  },
  {
    id: 9,
    type: 'technical',
    question: 'In database management systems, what does the "A" in ACID stand for?',
    options: ['Aggregation', 'Atomicity', 'Authority', 'Association'],
    correctAnswer: 1
  },
  {
    id: 10,
    type: 'logical',
    question: 'Find the odd one out: Array, Stack, Queue, Compiler.',
    options: ['Array', 'Stack', 'Queue', 'Compiler'],
    correctAnswer: 3
  }
];

export const MOCK_INTERVIEW_QUESTIONS: Record<string, InterviewQuestion[]> = {
  default: [
    { id: 1, type: 'technical', question: 'Can you describe the architectural pattern of a system you recently built or studied?' },
    { id: 2, type: 'problemSolving', question: 'How do you approach debugging a critical production bug under time pressure?' },
    { id: 3, type: 'communication', question: 'How do you communicate technical technicalities to non-technical stakeholders?' },
    { id: 4, type: 'confidence', question: 'Tell me about a time you made a significant technical mistake. How did you handle it?' }
  ],
  'Frontend Developer': [
    { id: 1, type: 'technical', question: 'Explain the difference between Virtual DOM and Real DOM in React, and how reconciliation works.' },
    { id: 2, type: 'problemSolving', question: 'A web app is experiencing sluggish rendering. What profiling steps and optimizations would you take?' },
    { id: 3, type: 'communication', question: 'How would you explain the benefits of switching to TypeScript to a junior designer who only knows CSS?' },
    { id: 4, type: 'confidence', question: 'Why should we choose you over other developers who have more years of React experience?' }
  ],
  'Backend Developer': [
    { id: 1, type: 'technical', question: 'How do database indexes speed up read operations, and what are the write-performance trade-offs?' },
    { id: 2, type: 'problemSolving', question: 'Your API server is experiencing sudden CPU spikes causing timeout errors. How do you isolate the bottleneck?' },
    { id: 3, type: 'communication', question: 'How do you document REST APIs effectively for third-party consumers who have limited dev context?' },
    { id: 4, type: 'confidence', question: 'A senior lead proposes an outdated database schema. How do you challenge this confidently without causing friction?' }
  ]
};

// Generates dynamic courses based on Role and Level to keep the app rich for any selected job role
export function getCourseModulesForRole(role: string, level: 'Beginner' | 'Intermediate' | 'Advanced'): CourseModule[] {
  const roleName = role || 'Software Developer';

  if (level === 'Beginner') {
    return [
      {
        id: 'mod1',
        title: `Foundations of ${roleName}`,
        description: 'Understand the basic syntax, concepts, and setups required to start building applications.',
        topics: [
          {
            id: 'mod1_t1',
            title: `Introduction to ${roleName}`,
            description: `Core concepts, terminology, and setting up the developer environment for ${roleName}.`,
            content: `Welcome to the learning path for ${roleName}! In this module, we explore what a ${roleName} does on a daily basis. We will set up our local development environment, learn standard command-line tools, version control with Git, and initialize our first basic sandbox project. Familiarizing yourself with syntax standards and code editor features is key at this stage.`,
            examples: [
              'Installing standard system dependencies',
              'Setting up visual code editors and linter plug-ins',
              'Creating a repository and pushing code to GitHub'
            ],
            notes: [
              'Make sure your Git is configured with your email and name.',
              'Spend time understanding local compilation and execution logs.'
            ],
            quiz: [
              {
                id: 1,
                question: `What is the primary role of a ${roleName}?`,
                options: [
                  'To design flyers and printed marketing materials',
                  'To implement features, write code, and solve technical hurdles in this domain',
                  'To manage payroll and business accounting',
                  'To perform network cabling'
                ],
                correctAnswer: 1
              },
              {
                id: 2,
                question: 'Why is Git version control crucial in collaborative software development?',
                options: [
                  'It compiles the code to binary packages.',
                  'It encrypts user passwords in databases.',
                  'It tracks file changes, resolves code conflicts, and maintains history.',
                  'It speeds up standard browser rendering.'
                ],
                correctAnswer: 2
              }
            ],
            videoUrl: 'https://www.youtube.com/embed/dQw4w9WgXcQ' // Standard mock educational link
          },
          {
            id: 'mod1_t2',
            title: 'Core Syntax & Control Flows',
            description: 'Building blocks, decision structures, loops, and logic handling.',
            content: 'Now that the workspace is ready, we dive into logic creation. Learn how conditional structures, loops, iteration, and functional blocks combine to execute programmatic tasks. Every decision branches execution, which is foundational to resolving user requests.',
            examples: [
              'Using if-else branches and switch parameters',
              'Iterating over sets using for-loops and while-loops',
              'Declaring reusable utility functions'
            ],
            notes: [
              'Always avoid writing infinite loops that freeze processes.',
              'Use descriptive names for variables rather than short letters.'
            ],
            quiz: [
              {
                id: 1,
                question: 'Which block executes when none of the specified conditional branches match?',
                options: ['catch', 'switch', 'else or default', 'finally'],
                correctAnswer: 2
              },
              {
                id: 2,
                question: 'What is a key benefit of breaking code into reusable functions?',
                options: [
                  'It makes the code execute 100x faster.',
                  'It prevents code duplication and improves readability/testability.',
                  'It forces the browser to use dark mode.',
                  'It increases lines of code for salary negotiation.'
                ],
                correctAnswer: 1
              }
            ],
            videoUrl: 'https://www.youtube.com/embed/dQw4w9WgXcQ'
          }
        ]
      },
      {
        id: 'mod2',
        title: 'Placement Preparation & Integration',
        description: 'Bridge the gap between basic concepts and actual employment readiness.',
        topics: [
          {
            id: 'mod2_t1',
            title: 'Common Placement Coding Questions',
            description: 'Algorithms, data manipulation, and simple optimization structures.',
            content: 'Placement tests evaluate your ability to think programmatically. We cover operations on collections, string transformations, finding elements, and managing time complexity boundaries. Practice analyzing edges, handling null/empty states, and writing dry code.',
            examples: [
              'Finding duplicate records inside list collections',
              'Reversing words in descriptive strings efficiently',
              'Writing linear searches and binary array looks'
            ],
            notes: [
              'Think out loud when solving logical questions.',
              'Optimize your loops to avoid O(n^2) when O(n) is achievable.'
            ],
            quiz: [
              {
                id: 1,
                question: 'Which of the following describes linear search complexity?',
                options: ['O(log n)', 'O(1)', 'O(n)', 'O(n^2)'],
                correctAnswer: 2
              }
            ],
            videoUrl: 'https://www.youtube.com/embed/dQw4w9WgXcQ'
          }
        ]
      }
    ];
  } else if (level === 'Intermediate') {
    return [
      {
        id: 'mod1',
        title: 'Coding Practice & Performance Optimization',
        description: 'Shift your focus to writing clean, optimized, and performant logic.',
        topics: [
          {
            id: 'mod1_t1',
            title: 'Algorithmic Problem Solving & Code Elegance',
            description: 'Solving complex placement problems and choosing correct algorithms.',
            content: 'At the intermediate level, compiling is not enough; writing high-efficiency, readable logic is essential. We explore algorithm designs like sliding windows, hashing for index lookups, recursion, and stack manipulation. We learn how to pick optimal data structures to save computation and RAM.',
            examples: [
              'Implementing two-pointer techniques on sorted inputs',
              'Using key-value HashMaps to search elements in O(1) time',
              'Solving tree traversal recursion structures'
            ],
            notes: [
              'Document complex logic blocks with concise code comments.',
              'Write unit tests to capture regression errors proactively.'
            ],
            quiz: [
              {
                id: 1,
                question: 'Why is a HashMap search typically O(1) whereas array searches are O(n)?',
                options: [
                  'HashMap uses a hashing function to jump directly to the index.',
                  'HashMap iterates from both ends of the list.',
                  'HashMap uses secondary hardware storage.',
                  'HashMap has shorter lines of code.'
                ],
                correctAnswer: 0
              }
            ],
            videoUrl: 'https://www.youtube.com/embed/dQw4w9WgXcQ'
          }
        ]
      },
      {
        id: 'mod2',
        title: 'Removing Placement Fear & Boosting Confidence',
        description: 'Mindset conditioning, mock placement techniques, and communication structures.',
        topics: [
          {
            id: 'mod2_t1',
            title: 'Best Technical Approaches in Job Placement',
            description: 'How to pitch your answers, handle tricky questions, and build high confidence.',
            content: 'Fear of failure ruins many interviews. The secret is structured presentation. Use the STAR methodology (Situation, Task, Action, Result) for behavioral prompts. For technical questions, state assumptions, explain your approach first, write code, dry run it, and then suggest optimizations. This shows senior engineers your problem-solving process.',
            examples: [
              'Structuring a system explanation using architectural diagrams',
              'Handling an unknown topic gracefully by explaining parallel domains',
              'Using deep breathing to stay calm when an interviewer rejects an answer'
            ],
            notes: [
              'Never say "I don\'t know" and stop. Say "I haven\'t used that, but based on my knowledge of X, I expect..."',
              'Keep a structured portfolio of your Github projects ready to discuss.'
            ],
            quiz: [
              {
                id: 1,
                question: 'What does the STAR methodology stand for?',
                options: [
                  'Strategy, Technicality, Action, Resourcefulness',
                  'System, Task, Analytics, Readiness',
                  'Situation, Task, Action, Result',
                  'Syntax, Timing, API, Response'
                ],
                correctAnswer: 2
              }
            ],
            videoUrl: 'https://www.youtube.com/embed/dQw4w9WgXcQ'
          }
        ]
      }
    ];
  } else {
    // Advanced level
    return [
      {
        id: 'mod1',
        title: 'Motivation & Architectural Leadership',
        description: 'Advanced design principles, career mentoring, and system architecture guides.',
        topics: [
          {
            id: 'mod1_t1',
            title: 'Design Patterns & System Scalability',
            description: 'Architecting for high availability, fault tolerance, and clean coding guidelines.',
            content: 'As an Advanced, your role is to design resilient systems and mentor others. We cover architectural patterns (Microservices, Event-Driven Architecture, Serverless), SOLID design principles, clean code metrics, database sharding, and caching strategies. Motivation at this level comes from taking ownership and creating high-impact solutions.',
            examples: [
              'Designing a global distributed cache setup to reduce db load',
              'Implementing SOLID design principles to make systems extensible',
              'Refactoring legacy code bases safely using feature flags'
            ],
            notes: [
              'Keep architectures as simple as possible. Premature optimization is the root of all evil.',
              'Prioritize security, encryption, and OAuth standards in all modern systems.'
            ],
            quiz: [
              {
                id: 1,
                question: 'Which SOLID principle states that classes should be open for extension but closed for modification?',
                options: [
                  'Single Responsibility Principle',
                  'Open/Closed Principle',
                  'Liskov Substitution Principle',
                  'Interface Segregation Principle'
                ],
                correctAnswer: 1
              }
            ],
            videoUrl: 'https://www.youtube.com/embed/dQw4w9WgXcQ'
          }
        ]
      }
    ];
  }
}
export const INTERVIEW_VIDEOS = [
  { title: 'Learn React Hooks in 10 Minutes', url: 'https://www.youtube.com/embed/LlvBzyy-558' },
  { title: 'System Design Basics', url: 'https://www.youtube.com/embed/m8IOf-utnpw' },
  { title: 'How to Crack Code Placement Interviews', url: 'https://www.youtube.com/embed/qg_zS55eIQA' }
];
